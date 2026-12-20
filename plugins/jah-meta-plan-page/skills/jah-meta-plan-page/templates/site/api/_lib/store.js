// Answers go to a PRIVATE Vercel Blob store. The package is loaded only when a client sends something.
export function blobStore() {
  return {
    async save(path, record) {
      const { put } = await import('@vercel/blob');
      await put(path, JSON.stringify(record), {
        access: 'private',
        contentType: 'application/json',
        addRandomSuffix: true,
      });
    },
  };
}
