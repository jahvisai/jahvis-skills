// A sample. `intake.py build-form` writes the real one for your client into the form folder.
export default {
  clientKey: 'sample-client',
  fields: { name: { type: 'text' }, 'goal.monthly_target': { type: 'number' }, 'access.dataset.exists': { type: 'select', options: ['Yes', 'No', 'Not sure'] } },
  known: ['name'],
  required: ['goal.monthly_target', 'access.dataset.exists'],
  steps: ['ad_account', 'page', 'instagram', 'dataset', 'card', 'limit'],
  limits: { maxFiles: 2, maxFileBytes: 1024, maxFieldChars: 100, maxNoteChars: 200, maxLinks: 2, maxBodyBytes: 20000 },
  allowedExtensions: ['png', 'txt'],
};
