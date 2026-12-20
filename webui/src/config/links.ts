// External links shared by the About page, header and footer.
// Keep every outside URL here so a dead link is fixed in one place.

/** The public repository. CI sets PUBLIC_REPO_URL; locally fall back to the real repo. */
export const repoUrl: string =
  import.meta.env.PUBLIC_REPO_URL || 'https://github.com/vredchenko/dance-of-the-fool';

export const repo = {
  home: repoUrl,
  issues: `${repoUrl}/issues`,
  newIssue: `${repoUrl}/issues/new`,
  // Public questions go to Discussions; each kind of conversation has its own category.
  discussions: `${repoUrl}/discussions`,
  discussionCategories: {
    story: `${repoUrl}/discussions/categories/the-story-spoilers`,
    method: `${repoUrl}/discussions/categories/the-translation-method`,
    corrections: `${repoUrl}/discussions/categories/corrections`,
  },
  license: `${repoUrl}/blob/main/LICENSE-CODE`,
  /** A file as of a commit or branch, e.g. a source chunk linked from a feedback report. */
  file: (ref: string, path: string) => `${repoUrl}/blob/${ref}/${path}`,
  releases: `${repoUrl}/releases/latest`,
  download: (file: string) => `${repoUrl}/releases/latest/download/${file}`,
};

/** The author and publisher. Link to their pages rather than copying details, so they stay current. */
export const publisher = {
  nameLatin: 'Old Lion Publishing House',
  nameCyrillic: 'Видавництво Старого Лева',
  home: 'https://starylev.com.ua/',
  authorPage: 'https://starylev.com.ua/old-lion/author/illarion-pavlyuk',
  bookPage: 'https://starylev.com.ua/tanec-nedoumka',
  foreignRights: 'https://starylev.com.ua/foreign-rights',
};

export const stores = {
  oldLion: publisher.bookPage,
  yakaboo: 'https://www.yakaboo.ua/ua/tanec-nedoumka.html',
  abukAudiobook: 'https://abuk.com.ua/catalog/books/3931',
  goodreads: 'https://www.goodreads.com/book/show/49447405',
};

/** Feral Historian's video review of the novel, made from this translation. */
export const videoReview = {
  title: 'The Dance of the Fool: Chimeras and Conquistadors',
  url: 'https://www.youtube.com/watch?v=o8YN6-iJuWg',
  channel: 'Feral Historian',
  channelHandle: '@feralhistorian',
  channelUrl: 'https://www.youtube.com/@feralhistorian',
};

/** The maintainer's public channels. No email or LinkedIn, by the owner's choice. */
export const maintainer = {
  site: 'https://tinkerlab.dev/',
  siteLabel: 'tinkerlab.dev',
  github: 'https://github.com/vredchenko',
  githubHandle: '@vredchenko',
};
