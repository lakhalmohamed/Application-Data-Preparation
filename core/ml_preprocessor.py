"""
Module: core/ml_preprocessor.py
Description: Machine Learning preparation engine constructing Scikit-learn Pipelines
             and ColumnTransformers with zero train-to-test data leakage, task inference,
             class imbalance auditing, and model recommendation.
"""

from typing import Dict, List, Any, Optional, Tuple, Union
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin, clone
from sklearn.model_selection import (
    train_test_split,
    cross_validate,
    StratifiedKFold,
    KFold,
    RepeatedStratifiedKFold,
    RepeatedKFold,
    TimeSeriesSplit
)
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.ensemble import (
    RandomForestClassifier, RandomForestRegressor, GradientBoostingClassifier, GradientBoostingRegressor
)
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.preprocessing import (
    StandardScaler,
    MinMaxScaler,
    RobustScaler,
    OneHotEncoder,
    OrdinalEncoder,
    LabelEncoder,
    TargetEncoder
)
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline


CATEGORICAL_ENCODERS = ["onehot", "ordinal", "target", "frequency", "none"]
RESAMPLING_METHODS = ["none", "smote"]
CV_MODELS = ["auto", "logistic_regression", "ridge", "random_forest", "gradient_boosting", "decision_tree", "knn"]


class FrequencyEncoder(BaseEstimator, TransformerMixin):
    """Replaces each category by its relative frequency observed during fit (unseen -> 0)."""

    def fit(self, X, y=None):
        X = pd.DataFrame(X)
        self.feature_names_in_ = np.array([str(c) for c in X.columns], dtype=object)
        self.mappings_ = [X[c].value_counts(normalize=True).to_dict() for c in X.columns]
        return self

    def transform(self, X):
        X = pd.DataFrame(X)
        out = np.zeros(X.shape, dtype=float)
        for i, col in enumerate(X.columns):
            out[:, i] = X[col].map(self.mappings_[i]).fillna(0.0).astype(float).to_numpy()
        return out

    def get_feature_names_out(self, input_features=None):
        names = input_features if input_features is not None else self.feature_names_in_
        return np.array([f"{n}_freq" for n in names], dtype=object)


class OrderedCategoryEncoder(BaseEstimator, TransformerMixin):
    """Maps each category to its rank in a user/LLM-provided order (unknown -> -1)."""

    def __init__(self, orders=None):
        self.orders = orders

    def fit(self, X, y=None):
        X = pd.DataFrame(X)
        self.feature_names_in_ = np.array([str(c) for c in X.columns], dtype=object)
        orders = self.orders or [sorted(X[c].dropna().astype(str).unique()) for c in X.columns]
        self.mappings_ = [{str(v): float(i) for i, v in enumerate(o)} for o in orders]
        return self

    def transform(self, X):
        X = pd.DataFrame(X)
        out = np.zeros(X.shape, dtype=float)
        for i, col in enumerate(X.columns):
            out[:, i] = X[col].astype(str).map(self.mappings_[i]).fillna(-1.0).astype(float).to_numpy()
        return out

    def get_feature_names_out(self, input_features=None):
        names = input_features if input_features is not None else self.feature_names_in_
        return np.array([f"{n}_rank" for n in names], dtype=object)


class MLTaskType:
    BINARY_CLASSIFICATION = "Classification Binaire"
    MULTICLASS_CLASSIFICATION = "Classification Multiclasse"
    REGRESSION = "Régression"
    UNSUPERVISED = "Apprentissage Non Supervisé"


MODEL_RECOMMENDATIONS = {
    MLTaskType.BINARY_CLASSIFICATION: [
        {"name": "Régression Logistique", "type": "Linéaire", "scaling_needed": True, "notes": "Interprétable, rapide, nécessite mise à l'échelle (Standard/Robust)."},
        {"name": "Random Forest", "type": "Ensemble (Arbres)", "scaling_needed": False, "notes": "Robuste aux outliers, capture les non-linéarités, pas besoin de scaling."},
        {"name": "SVM (Support Vector Machine)", "type": "Géométrique", "scaling_needed": True, "notes": "Efficace en haute dimension, très sensible à la mise à l'échelle."},
        {"name": "KNN (K-Nearest Neighbors)", "type": "Basé sur les distances", "scaling_needed": True, "notes": "Sensible aux échelles et à la dimensionnalité."},
        {"name": "Arbre de Décision", "type": "Arbre", "scaling_needed": False, "notes": "Très lisible, sensible au surapprentissage, pas besoin de scaling."}
    ],
    MLTaskType.MULTICLASS_CLASSIFICATION: [
        {"name": "Random Forest", "type": "Ensemble (Arbres)", "scaling_needed": False, "notes": "Excellente généralisation multiclasse sans scaling obligatoire."},
        {"name": "Régression Logistique (Multinomiale)", "type": "Linéaire", "scaling_needed": True, "notes": "Solide référence linéaire, normalisation requise."},
        {"name": "Naive Bayes", "type": "Probabiliste", "scaling_needed": False, "notes": "Très rapide, performant sur données textuelles ou catégorielles."},
        {"name": "Arbre de Décision", "type": "Arbre", "scaling_needed": False, "notes": "Facilement interprétable."}
    ],
    MLTaskType.REGRESSION: [
        {"name": "Régression Linéaire / Ridge", "type": "Linéaire", "scaling_needed": True, "notes": "Indispensable d'harmoniser les échelles pour régularisation Ridge/Lasso."},
        {"name": "Random Forest Regressor", "type": "Ensemble (Arbres)", "scaling_needed": False, "notes": "Gère naturellement les non-linéarités et interactions."},
        {"name": "Gradient Boosting (GBR)", "type": "Ensemble (Boosting)", "scaling_needed": False, "notes": "Hautes performances prédictives."},
        {"name": "SVR (Support Vector Regression)", "type": "Géométrique", "scaling_needed": True, "notes": "Nécessite impérativement des variables standardisées."}
    ],
    MLTaskType.UNSUPERVISED: [
        {"name": "K-Means", "type": "Clustering", "scaling_needed": True, "notes": "Calcule des distances euclidiennes : Standardisation impérative."},
        {"name": "PCA (Analyse en Composantes Principales)", "type": "Réduction de dimension", "scaling_needed": True, "notes": "Standardisation nécessaire pour éviter la domination des fortes variances."},
        {"name": "DBSCAN", "type": "Clustering basé sur la densité", "scaling_needed": True, "notes": "Sensible au choix d'epsilon et aux différentes échelles des variables."}
    ]
}


class MLPreprocessor:
    """Prepares datasets for ML ensuring zero train-to-test leakage."""

    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()

    @staticmethod
    def infer_task_type(target_series: pd.Series) -> Tuple[str, Dict[str, Any]]:
        """
        Infers whether the task is binary classification, multiclass, or regression.
        """
        non_null = target_series.dropna()
        n_unique = non_null.nunique()

        if n_unique == 2:
            task = MLTaskType.BINARY_CLASSIFICATION
        elif pd.api.types.is_numeric_dtype(non_null):
            if n_unique > 20 or (pd.api.types.is_float_dtype(non_null) and n_unique > 10):
                task = MLTaskType.REGRESSION
            else:
                task = MLTaskType.MULTICLASS_CLASSIFICATION
        else:
            task = MLTaskType.MULTICLASS_CLASSIFICATION

        # Imbalance analysis for classification
        imbalance_info = {}
        if task in [MLTaskType.BINARY_CLASSIFICATION, MLTaskType.MULTICLASS_CLASSIFICATION]:
            counts = non_null.value_counts()
            pcts = non_null.value_counts(normalize=True) * 100
            min_pct = pcts.min()
            max_pct = pcts.max()
            ratio = round(max_pct / min_pct, 2) if min_pct > 0 else 0
            is_imbalanced = ratio >= 3.0

            imbalance_info = {
                "class_counts": counts.to_dict(),
                "class_percentages": pcts.round(2).to_dict(),
                "imbalance_ratio": ratio,
                "is_imbalanced": is_imbalanced,
                "warning": f"Déséquilibre notable des classes (ratio 1:{ratio})." if is_imbalanced else "Classes équilibrées."
            }

        return task, imbalance_info

    def check_data_leakage(self, target_col: str, feature_cols: List[str]) -> List[Dict[str, Any]]:
        """
        Scans feature columns for potential data leakage indicators:
        - Perfect or near-perfect correlation (> 0.98) with target
        - Column name containing target name or ID
        """
        leakage_warnings = []
        target = self.df[target_col]

        for col in feature_cols:
            # Name leak check
            if target_col.lower() in col.lower() and col.lower() != target_col.lower():
                leakage_warnings.append({
                    "column": col,
                    "type": "Fuite par intitulé",
                    "reason": f"Le nom '{col}' contient l'intitulé de la cible '{target_col}'."
                })

            # High correlation check
            if pd.api.types.is_numeric_dtype(target) and pd.api.types.is_numeric_dtype(self.df[col]):
                try:
                    corr = abs(self.df[[col, target_col]].dropna().corr().iloc[0, 1])
                    if corr >= 0.98:
                        leakage_warnings.append({
                            "column": col,
                            "type": "Corrélation quasi-parfaite",
                            "reason": f"Corrélation de {round(corr, 4)} avec la variable cible (probable variable dérivée ou identique)."
                        })
                except Exception:
                    pass

        return leakage_warnings

    @staticmethod
    def _build_preprocessor(
        numeric_features: List[str],
        categorical_features: List[str],
        numeric_scaler: str,
        categorical_encoder: str,
        supervised_task: Optional[str] = None,
        random_state: int = 42,
        ordinal_orders: Optional[Dict[str, List[str]]] = None
    ) -> ColumnTransformer:
        """Builds the (unfitted) ColumnTransformer for numeric and categorical features."""
        if categorical_encoder not in CATEGORICAL_ENCODERS:
            raise ValueError(f"Encodage catégoriel inconnu : {categorical_encoder}. Valeurs possibles : {CATEGORICAL_ENCODERS}")

        num_transformers = [("imputer", SimpleImputer(strategy="median"))]
        if numeric_scaler == "standard":
            num_transformers.append(("scaler", StandardScaler()))
        elif numeric_scaler == "minmax":
            num_transformers.append(("scaler", MinMaxScaler()))
        elif numeric_scaler == "robust":
            num_transformers.append(("scaler", RobustScaler()))
        num_pipeline = Pipeline(steps=num_transformers)

        cat_transformers = [("imputer", SimpleImputer(strategy="most_frequent"))]
        if categorical_encoder == "onehot":
            try:
                encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
            except TypeError:
                encoder = OneHotEncoder(handle_unknown="ignore", sparse=False)
            cat_transformers.append(("encoder", encoder))
        elif categorical_encoder == "ordinal":
            cat_transformers.append(("encoder", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)))
        elif categorical_encoder == "frequency":
            cat_transformers.append(("encoder", FrequencyEncoder()))
        elif categorical_encoder == "target":
            if supervised_task is None:
                raise ValueError("L'encodage par la cible (Target Encoding) nécessite une variable cible (mode supervisé).")
            target_type = "continuous" if supervised_task == MLTaskType.REGRESSION else "auto"
            cat_transformers.append(("encoder", TargetEncoder(target_type=target_type, random_state=random_state)))
        cat_pipeline = Pipeline(steps=cat_transformers)

        ordinal_orders = {c: [str(v) for v in o] for c, o in (ordinal_orders or {}).items() if c in categorical_features and o}
        ordered_cols = list(ordinal_orders)
        categorical_features = [c for c in categorical_features if c not in ordinal_orders]

        transformers = []
        if numeric_features:
            transformers.append(("num", num_pipeline, numeric_features))
        if ordered_cols:
            transformers.append(("ord", Pipeline(steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("encoder", OrderedCategoryEncoder(orders=[ordinal_orders[c] for c in ordered_cols])),
            ]), ordered_cols))
        if categorical_features:
            transformers.append(("cat", cat_pipeline, categorical_features))

        if not transformers:
            raise ValueError("Aucune variable exploitable sélectionnée pour la préparation.")

        return ColumnTransformer(transformers=transformers, remainder="drop")

    @staticmethod
    def _smote_k_neighbors(y: pd.Series, n_splits: int = 1) -> int:
        """Largest valid k_neighbors (<= 5) given the minority class size (per CV training fold)."""
        min_count = int(pd.Series(y).value_counts().min())
        if n_splits > 1:
            min_count = int(min_count * (n_splits - 1) / n_splits)
        return min(5, min_count - 1)

    @staticmethod
    def _cv_estimator(task_type: str, cv_model: str, random_state: int):
        is_clf = task_type != MLTaskType.REGRESSION
        if cv_model == "auto":
            cv_model = "logistic_regression" if is_clf else "ridge"
        if cv_model == "random_forest":
            if is_clf:
                return "Random Forest", RandomForestClassifier(n_estimators=200, random_state=random_state, n_jobs=-1)
            return "Random Forest", RandomForestRegressor(n_estimators=200, random_state=random_state, n_jobs=-1)
        if cv_model == "gradient_boosting":
            cls = GradientBoostingClassifier if is_clf else GradientBoostingRegressor
            return "Gradient Boosting", cls(n_estimators=150, max_depth=3, random_state=random_state)
        if cv_model == "decision_tree":
            cls = DecisionTreeClassifier if is_clf else DecisionTreeRegressor
            return "Arbre de Décision", cls(max_depth=8, random_state=random_state)
        if cv_model == "knn":
            return "KNN", (KNeighborsClassifier if is_clf else KNeighborsRegressor)(n_neighbors=7)
        if cv_model == "logistic_regression" and is_clf:
            return "Régression Logistique", LogisticRegression(max_iter=2000)
        if cv_model == "ridge" and not is_clf:
            return "Ridge", Ridge()
        raise ValueError(f"Modèle de validation croisée '{cv_model}' incompatible avec la tâche '{task_type}'.")

    def _cross_validate(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        preprocessor: ColumnTransformer,
        task_type: str,
        cv_folds: int,
        cv_model: str,
        resampling: str,
        split_strategy: str,
        random_state: int,
        cv_repeats: int = 1
    ) -> Dict[str, Any]:
        """
        K-fold cross-validation on the TRAINING split only. Preprocessing and SMOTE are
        refitted inside each fold, so validation folds never leak into fitting.
        """
        is_clf = task_type != MLTaskType.REGRESSION
        model_name, model = self._cv_estimator(task_type, cv_model, random_state)

        cv_repeats = max(1, int(cv_repeats or 1))
        if split_strategy == "chronological":
            splitter, splitter_name = TimeSeriesSplit(n_splits=cv_folds), "TimeSeriesSplit"
            cv_repeats = 1
        elif cv_repeats > 1:
            cls = RepeatedStratifiedKFold if is_clf else RepeatedKFold
            splitter = cls(n_splits=cv_folds, n_repeats=cv_repeats, random_state=random_state)
            splitter_name = cls.__name__
        elif is_clf:
            splitter = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=random_state)
            splitter_name = "StratifiedKFold"
        else:
            splitter = KFold(n_splits=cv_folds, shuffle=True, random_state=random_state)
            splitter_name = "KFold"

        steps = [("preprocessor", clone(preprocessor))]
        if resampling == "smote" and is_clf:
            k = self._smote_k_neighbors(y_train, cv_folds)
            if k >= 1:
                steps.append(("smote", SMOTE(k_neighbors=k, random_state=random_state)))
        steps.append(("model", model))
        estimator = ImbPipeline(steps=steps)

        if task_type == MLTaskType.BINARY_CLASSIFICATION:
            scoring = {"accuracy": "accuracy", "balanced_accuracy": "balanced_accuracy",
                       "f1_macro": "f1_macro", "roc_auc": "roc_auc"}
        elif is_clf:
            scoring = {"accuracy": "accuracy", "balanced_accuracy": "balanced_accuracy", "f1_macro": "f1_macro"}
        else:
            scoring = {"r2": "r2", "rmse": "neg_root_mean_squared_error", "mae": "neg_mean_absolute_error"}

        scores = cross_validate(estimator, X_train, y_train, cv=splitter, scoring=scoring, error_score="raise")

        metrics = {}
        for name in scoring:
            vals = scores[f"test_{name}"]
            if name in ("rmse", "mae"):
                vals = -vals
            metrics[name] = {
                "mean": round(float(np.mean(vals)), 4),
                "std": round(float(np.std(vals)), 4),
                "folds": [round(float(v), 4) for v in vals]
            }

        return {
            "n_folds": cv_folds,
            "n_repeats": cv_repeats,
            "fit_seconds": round(float(np.sum(scores["fit_time"])), 3),
            "splitter": splitter_name,
            "model": model_name,
            "smote_in_folds": any(name == "smote" for name, _ in steps),
            "metrics": metrics
        }

    def build_supervised_pipeline(
        self,
        target_col: str,
        feature_cols: Optional[List[str]] = None,
        test_size: float = 0.2,
        split_strategy: str = "stratified",
        temporal_col: Optional[str] = None,
        numeric_scaler: str = "standard",
        categorical_encoder: str = "onehot",
        random_state: int = 42,
        resampling: str = "none",
        cv_folds: int = 0,
        cv_model: str = "auto",
        cv_repeats: int = 1,
        ordinal_orders: Optional[Dict[str, List[str]]] = None
    ) -> Dict[str, Any]:
        """
        Builds and fits Scikit-learn Pipeline on training split with zero data leakage.
        
        Args:
            target_col: Name of target variable y.
            feature_cols: List of features X (auto-selected if None).
            test_size: Test split proportion (e.g. 0.2).
            split_strategy: 'stratified', 'random', or 'chronological'.
            temporal_col: Column name used if split_strategy is 'chronological'.
            numeric_scaler: 'standard', 'minmax', 'robust', or 'none'.
            categorical_encoder: 'onehot', 'ordinal', 'target', 'frequency', or 'none'.
            random_state: Random seed for reproducibility.
            resampling: 'none' or 'smote' (oversampling of the training split only).
            cv_folds: Cross-validation folds on the training split (0 or 1 disables it).
            cv_model: Baseline CV estimator: 'auto', 'logistic_regression', 'random_forest', 'ridge'.
            
        Returns:
            Dictionary with prepared splits (X_train_df, X_test_df, y_train, y_test),
            pipeline, task_type, feature_names, leakage_warnings, etc.
        """
        if target_col not in self.df.columns:
            raise KeyError(f"Variable cible introuvable : {target_col}")

        # Drop rows where target is NaN
        clean_df = self.df.dropna(subset=[target_col]).copy()
        dropped_target_na = len(self.df) - len(clean_df)

        # Infer task
        task_type, imbalance_info = self.infer_task_type(clean_df[target_col])

        # Determine feature columns
        if feature_cols is None:
            feature_cols = [c for c in clean_df.columns if c != target_col]
        else:
            feature_cols = [c for c in feature_cols if c in clean_df.columns and c != target_col]

        leakage_warnings = self.check_data_leakage(target_col, feature_cols)

        X = clean_df[feature_cols].copy()
        y = clean_df[target_col].copy()

        # Handle target label encoding for classification if non-numeric
        label_encoder = None
        if task_type in [MLTaskType.BINARY_CLASSIFICATION, MLTaskType.MULTICLASS_CLASSIFICATION]:
            if not pd.api.types.is_numeric_dtype(y) or pd.api.types.is_object_dtype(y):
                label_encoder = LabelEncoder()
                y_encoded = label_encoder.fit_transform(y.astype(str))
                y = pd.Series(y_encoded, index=clean_df.index, name=target_col)

        # Split Data with Zero Leakage
        if split_strategy == "chronological" and temporal_col and temporal_col in clean_df.columns:
            # Sort by temporal column and split sequentially
            sorted_indices = clean_df[temporal_col].sort_values().index
            split_idx = int(len(sorted_indices) * (1.0 - test_size))
            train_idx = sorted_indices[:split_idx]
            test_idx = sorted_indices[split_idx:]
            X_train, X_test = X.loc[train_idx], X.loc[test_idx]
            y_train, y_test = y.loc[train_idx], y.loc[test_idx]
        elif split_strategy == "stratified" and task_type in [MLTaskType.BINARY_CLASSIFICATION, MLTaskType.MULTICLASS_CLASSIFICATION]:
            # Stratified split ensures equal class representation in train and test
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=test_size, random_state=random_state, stratify=y
            )
        else:
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=test_size, random_state=random_state
            )

        # Separate numeric and categorical features
        numeric_features = X_train.select_dtypes(include=[np.number]).columns.tolist()
        categorical_features = [c for c in X_train.columns if c not in numeric_features]

        if resampling not in RESAMPLING_METHODS:
            raise ValueError(f"Méthode de rééchantillonnage inconnue : {resampling}. Valeurs possibles : {RESAMPLING_METHODS}")

        preprocessor = self._build_preprocessor(
            numeric_features, categorical_features, numeric_scaler, categorical_encoder,
            supervised_task=task_type, random_state=random_state, ordinal_orders=ordinal_orders
        )

        # Cross-validation on the training split (test split is never used)
        cv_results = None
        if cv_folds and int(cv_folds) >= 2:
            try:
                cv_results = self._cross_validate(
                    X_train, y_train, preprocessor, task_type, int(cv_folds), cv_model,
                    resampling, split_strategy, random_state, cv_repeats
                )
            except Exception as e:
                cv_results = {"n_folds": int(cv_folds), "error": str(e)}

        # FIT STRICTLY ON TRAIN SPLIT ONLY (ZERO DATA LEAKAGE)
        X_train_prep_arr = preprocessor.fit_transform(X_train, y_train)
        X_test_prep_arr = preprocessor.transform(X_test)

        # Extract generated feature names
        try:
            out_features = preprocessor.get_feature_names_out()
            # Clean prefixes like 'num__', 'ord__' and 'cat__'
            clean_names = [name.replace("num__", "").replace("ord__", "").replace("cat__", "") for name in out_features]
        except Exception:
            clean_names = [f"feat_{i}" for i in range(X_train_prep_arr.shape[1])]

        X_train_prep_df = pd.DataFrame(X_train_prep_arr, columns=clean_names, index=X_train.index)
        X_test_prep_df = pd.DataFrame(X_test_prep_arr, columns=clean_names, index=X_test.index)

        # SMOTE oversampling on the prepared TRAINING split only (test split stays untouched)
        resampling_info = {"method": resampling, "applied": False}
        if resampling == "smote":
            if task_type == MLTaskType.REGRESSION:
                resampling_info["reason"] = "SMOTE ne s'applique qu'aux tâches de classification."
            elif categorical_features and categorical_encoder == "none":
                raise ValueError("SMOTE nécessite des variables numériques : choisissez un encodage catégoriel.")
            else:
                before = {str(c): int(v) for c, v in y_train.value_counts().sort_index().items()}
                k = self._smote_k_neighbors(y_train)
                if k < 1:
                    resampling_info["reason"] = "Classe minoritaire trop petite pour SMOTE (au moins 2 exemples requis)."
                else:
                    smote = SMOTE(k_neighbors=k, random_state=random_state)
                    X_res, y_res = smote.fit_resample(X_train_prep_df.astype(float), y_train)
                    X_train_prep_df = pd.DataFrame(np.asarray(X_res), columns=clean_names)
                    y_train = pd.Series(np.asarray(y_res), name=target_col)
                    resampling_info.update({
                        "applied": True,
                        "k_neighbors": k,
                        "class_counts_before": before,
                        "class_counts_after": {str(c): int(v) for c, v in y_train.value_counts().sort_index().items()},
                        "n_synthetic_samples": int(len(y_train) - sum(before.values()))
                    })

        recommended_models = MODEL_RECOMMENDATIONS.get(task_type, [])

        return {
            "mode": "supervised",
            "task_type": task_type,
            "target_col": target_col,
            "dropped_target_na": dropped_target_na,
            "imbalance_info": imbalance_info,
            "leakage_warnings": leakage_warnings,
            "split_strategy": split_strategy,
            "test_size": test_size,
            "random_state": random_state,
            "numeric_scaler": numeric_scaler,
            "categorical_encoder": categorical_encoder,
            "resampling": resampling,
            "resampling_info": resampling_info,
            "cv_folds": int(cv_folds or 0),
            "cv_model": cv_model,
            "cv_repeats": int(cv_repeats or 1),
            "ordinal_orders": {c: o for c, o in (ordinal_orders or {}).items() if c in categorical_features},
            "cv_results": cv_results,
            "pipeline": preprocessor,
            "label_encoder": label_encoder,
            "feature_names_in": feature_cols,
            "feature_names_out": clean_names,
            "X_train": X_train_prep_df,
            "X_test": X_test_prep_df,
            "y_train": y_train,
            "y_test": y_test,
            "recommended_models": recommended_models
        }

    def build_unsupervised_pipeline(
        self,
        feature_cols: Optional[List[str]] = None,
        numeric_scaler: str = "standard",
        categorical_encoder: str = "onehot"
    ) -> Dict[str, Any]:
        """
        Builds and fits an unsupervised preparation pipeline (e.g. for K-Means or PCA).
        """
        if feature_cols is None:
            # Auto-select non-constant columns
            feature_cols = [c for c in self.df.columns if self.df[c].nunique() > 1]

        X = self.df[feature_cols].copy()
        numeric_features = X.select_dtypes(include=[np.number]).columns.tolist()
        categorical_features = [c for c in X.columns if c not in numeric_features]

        preprocessor = self._build_preprocessor(
            numeric_features, categorical_features, numeric_scaler, categorical_encoder
        )
        X_prep_arr = preprocessor.fit_transform(X)

        try:
            out_features = preprocessor.get_feature_names_out()
            clean_names = [name.replace("num__", "").replace("cat__", "") for name in out_features]
        except Exception:
            clean_names = [f"feat_{i}" for i in range(X_prep_arr.shape[1])]

        X_prep_df = pd.DataFrame(X_prep_arr, columns=clean_names, index=X.index)
        recommended_models = MODEL_RECOMMENDATIONS.get(MLTaskType.UNSUPERVISED, [])

        return {
            "mode": "unsupervised",
            "task_type": MLTaskType.UNSUPERVISED,
            "numeric_scaler": numeric_scaler,
            "categorical_encoder": categorical_encoder,
            "pipeline": preprocessor,
            "feature_names_in": feature_cols,
            "feature_names_out": clean_names,
            "X_prepared": X_prep_df,
            "recommended_models": recommended_models
        }
