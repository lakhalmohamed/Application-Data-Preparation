// Uploaded files are stored as "<session_id>_<original name>"; show only the original name.
export const displayFileName = (name = '') => name.replace(/^session_\d+_[a-z0-9]+_/i, '');
