import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import {
  extractDriveDocumentId,
  isEmbeddableDocument,
  isPdfDocument,
  getDocumentViewerType,
  getDocumentEmbedUrl,
  getDocumentExternalUrl,
  getDocumentViewerPath,
  getDocumentDownloadUrl,
  resolveDocumentItems
} from '../src/utils/documentViewer.ts';
import { isHostedDocumentUrl, isHostedHtmlDocument, getDocumentDownloadPath } from '../src/utils/documentViewer.ts';
import { downloadHostedDocument } from '../src/utils/documentDownload.server.ts';

test('hosted recordings have downloads without being treated as document iframes', () => {
  const url = `https://asumed.eduvour.com/materials/sha256/${'b'.repeat(64)}.m4a`;
  assert.equal(getDocumentViewerType(url), 'none');
  assert.equal(getDocumentEmbedUrl(url), null);
  assert.match(getDocumentDownloadUrl(url), /^\/api\/material-download/);
});

test('downloads stream catalogue files with attachment filenames and do not follow redirects', async () => {
  const document = { id: 'doc', title: 'ملخص\r\nlung', url: `https://asumed.eduvour.com/materials/sha256/${'a'.repeat(64)}.pdf` };
  const response = await downloadHostedDocument(document, async (url, options) => {
    assert.equal(url, document.url);
    assert.equal(options.redirect, 'error');
    return new Response('%PDF', { headers: { 'Content-Type': 'application/pdf', 'Content-Length': '4' } });
  });
  assert.equal(response.headers.get('Content-Type'), 'application/pdf');
  assert.equal(response.headers.get('Content-Length'), '4');
  assert.match(response.headers.get('Content-Disposition'), /^attachment;.*filename\*=UTF-8''/);
  assert.match(response.headers.get('Content-Disposition'), /filename="lung\.pdf"/);
  assert.equal(await response.text(), '%PDF');

  const englishDoc = { id: 'doc2', title: 'Cardiovascular Physiology', url: `https://asumed.eduvour.com/materials/sha256/${'b'.repeat(64)}.pdf` };
  const engResp = await downloadHostedDocument(englishDoc, async () => new Response('%PDF', { headers: { 'Content-Type': 'application/pdf' } }));
  assert.equal(engResp.headers.get('Content-Disposition'), 'attachment; filename="Cardiovascular_Physiology.pdf"; filename*=UTF-8\'\'Cardiovascular%20Physiology.pdf');

  let fetched = false;
  assert.equal((await downloadHostedDocument({ ...document, url: 'http://localhost/private.pdf' }, async () => { fetched = true; })).status, 404);
  assert.equal(fetched, false);
  assert.equal((await downloadHostedDocument(document, async () => new Response('Missing', { status: 404 }))).status, 502);
});

test('hosted files embed directly and only immutable R2 documents can be downloaded', () => {
  const url = `https://asumed.eduvour.com/materials/sha256/${'a'.repeat(64)}.pdf`;
  assert.equal(getDocumentEmbedUrl(url), url);
  assert.equal(isHostedDocumentUrl(url), true);
  assert.equal(isHostedDocumentUrl(url + `?v=${'a'.repeat(64)}`), true);
  assert.equal(getDocumentEmbedUrl(url + `?v=${'a'.repeat(64)}`), url + `?v=${'a'.repeat(64)}`);
  assert.equal(isHostedDocumentUrl(url.replace('asumed.eduvour.com', 'asumed.eduvour.com.evil.test')), false);
  assert.equal(isHostedDocumentUrl(url + '?redirect=http://localhost'), false);
  assert.equal(isHostedDocumentUrl('http://127.0.0.1/private.pdf'), false);
  assert.equal(getDocumentDownloadPath('a/b', 'x&y'), '/api/material-download?material=a%2Fb&document=x%26y');
});

test('extractDriveDocumentId extracts IDs from valid Google Drive file URLs', () => {
  assert.equal(
    extractDriveDocumentId('https://drive.google.com/file/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs/view'),
    '1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs'
  );
  assert.equal(
    extractDriveDocumentId('https://drive.google.com/file/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs/preview?usp=sharing'),
    '1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs'
  );
  assert.equal(
    extractDriveDocumentId('https://drive.google.com/open?id=1234567890abcdef'),
    '1234567890abcdef'
  );
  assert.equal(
    extractDriveDocumentId('https://drive.google.com/uc?id=987654321fedcba'),
    '987654321fedcba'
  );
  assert.equal(
    extractDriveDocumentId('https://docs.google.com/document/d/docId12345/edit'),
    'docId12345'
  );
  assert.equal(
    extractDriveDocumentId('https://docs.google.com/presentation/d/slidesId67890/edit#slide=id.p'),
    'slidesId67890'
  );
});

test('extractDriveDocumentId excludes Google Drive folders and invalid inputs', () => {
  for (const url of ['https://asu2learn.asu.edu.eg/medicine/mod/resource/view.php?id=123', 'https://drive.google.com.evil.test/open?id=123']) {
    assert.equal(extractDriveDocumentId(url), null);
    assert.equal(getDocumentEmbedUrl(url), null);
    assert.equal(getDocumentDownloadUrl(url), null);
    assert.equal(getDocumentExternalUrl(url), url);
  }
  assert.equal(extractDriveDocumentId('https://drive.google.com/drive/folders/12345folderId'), null);
  assert.equal(extractDriveDocumentId('https://drive.google.com/drive/u/0/folders/67890folderId'), null);
  assert.equal(extractDriveDocumentId('https://t.me/asu_channel'), null);
  assert.equal(extractDriveDocumentId('https://youtube.com/watch?v=12345678901'), null);
  assert.equal(extractDriveDocumentId(''), null);
  assert.equal(extractDriveDocumentId(undefined), null);
});

test('isEmbeddableDocument correctly detects embeddable files', () => {
  assert.equal(isEmbeddableDocument('https://drive.google.com/file/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs/view'), true);
  assert.equal(isEmbeddableDocument('https://example.com/summary.pdf'), true);
  assert.equal(isEmbeddableDocument('https://example.com/summary.PDF?token=123'), true);
  assert.equal(isEmbeddableDocument({ url: 'https://drive.google.com/file/d/abc/view' }), true);

  assert.equal(isEmbeddableDocument('https://drive.google.com/drive/folders/batch-drive-123'), false);
  assert.equal(isEmbeddableDocument('https://t.me/telegram_channel'), false);
  assert.equal(isEmbeddableDocument('https://chat.whatsapp.com/invite123'), false);
  assert.equal(isEmbeddableDocument('https://youtube.com/watch?v=12345678901'), false);
  assert.equal(isEmbeddableDocument(null), false);
});

test('getDocumentEmbedUrl generates correct preview iframe URLs', () => {
  assert.equal(
    getDocumentEmbedUrl('https://drive.google.com/file/d/testFileId123/view?usp=sharing'),
    'https://drive.google.com/file/d/testFileId123/preview'
  );
  assert.equal(
    getDocumentEmbedUrl('https://docs.google.com/document/d/myDocId/edit'),
    'https://docs.google.com/document/d/myDocId/preview'
  );
  assert.equal(
    getDocumentEmbedUrl('https://example.com/notes.pdf'),
    'https://docs.google.com/viewer?url=https%3A%2F%2Fexample.com%2Fnotes.pdf&embedded=true'
  );
  assert.equal(getDocumentEmbedUrl('https://drive.google.com/drive/folders/folderId'), null);
  assert.equal(getDocumentEmbedUrl('https://t.me/channel'), null);
});

test('getDocumentExternalUrl and getDocumentViewerPath format correct destinations', () => {
  assert.equal(
    getDocumentExternalUrl('https://drive.google.com/file/d/file123/preview'),
    'https://drive.google.com/file/d/file123/view'
  );
  assert.equal(
    getDocumentExternalUrl('https://example.com/notes.pdf'),
    'https://example.com/notes.pdf'
  );
  assert.equal(getDocumentViewerPath('bld-dr-ahmed-notes'), '/viewer/bld-dr-ahmed-notes');
});

test('getDocumentDownloadUrl carries the immutable R2 URL and preserves existing downloads', () => {
  // Hosted R2 document with material and document IDs
  const hostedUrl = `https://asumed.eduvour.com/materials/sha256/${'b'.repeat(64)}.pdf`;
  assert.equal(
    getDocumentDownloadUrl(hostedUrl, 'material-123', 'doc-456'),
    `/api/material-download?material=material-123&source=${encodeURIComponent(hostedUrl)}&document=doc-456`
  );

  // Hosted R2 document with material ID only
  assert.equal(
    getDocumentDownloadUrl(hostedUrl, 'material-123'),
    `/api/material-download?material=material-123&source=${encodeURIComponent(hostedUrl)}`
  );

  // Hosted R2 document without IDs routes through streaming download rather than exposing raw bucket hash
  assert.equal(
    getDocumentDownloadUrl(hostedUrl, undefined, undefined, 'Histology Atlas'),
    `/api/material-download?url=${encodeURIComponent(hostedUrl)}&filename=Histology+Atlas`
  );

  // Google Drive document (zero-proxy direct download URL)
  assert.equal(
    getDocumentDownloadUrl('https://drive.google.com/file/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs/view'),
    'https://drive.google.com/uc?export=download&id=1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs'
  );
  assert.equal(
    getDocumentDownloadUrl('https://drive.google.com/open?id=1234567890abcdef'),
    'https://drive.google.com/uc?export=download&id=1234567890abcdef'
  );

  // Direct PDF and document files
  assert.equal(
    getDocumentDownloadUrl('https://example.com/histology_atlas.pdf?v=1'),
    'https://example.com/histology_atlas.pdf?v=1'
  );

  // Excluded or non-downloadable links
  assert.equal(getDocumentDownloadUrl('https://drive.google.com/drive/folders/folderId'), null);
  assert.equal(getDocumentDownloadUrl('https://t.me/asu_channel'), null);
  assert.equal(getDocumentDownloadUrl('https://youtube.com/watch?v=12345678901'), null);
  assert.equal(getDocumentDownloadUrl(undefined), null);
});

test('service worker streams eligible storage downloads directly and falls back on a CORS failure', async () => {
  const source = `https://asumed.eduvour.com/materials/sha256/${'b'.repeat(64)}.pdf`;
  const endpoint = getDocumentDownloadUrl(source, 'material-123', 'doc-456', 'Heart anatomy');
  const requests = [];
  let failR2 = false;
  const handlers = {};
  const context = vm.createContext({
    self: { addEventListener: (type, handler) => { handlers[type] = handler; }, location: new URL('https://asu.example') },
    URL, Response, caches: { open: async () => ({ match: async () => undefined }) },
    fetch: async (target, options) => {
      requests.push(target);
      if (target === source) {
        assert.deepEqual({ ...options }, { mode: 'cors', credentials: 'omit', redirect: 'error' });
        if (failR2) throw new TypeError('CORS');
        return new Response('PDF bytes', { headers: { 'Content-Type': 'application/pdf' } });
      }
      return new Response('Fallback attachment');
    }
  });
  vm.runInContext(readFileSync(new URL('../public/sw.js', import.meta.url), 'utf8'), context);
  const request = { url: 'https://asu.example' + endpoint, method: 'GET' };
  function intercept(value) {
    let response;
    handlers.fetch({ request: value, respondWith: pending => { response = pending; } });
    return response;
  }
  const direct = await intercept(request);
  assert.deepEqual(requests, [source]);
  assert.equal(await direct.text(), 'PDF bytes');
  assert.match(direct.headers.get('Content-Disposition'), /attachment;.*Heart%20anatomy\.pdf/);

  failR2 = true;
  assert.equal(await (await intercept(request)).text(), 'Fallback attachment');
  assert.deepEqual(requests, [source, source, request]);
  assert.equal(intercept({ ...request, url: 'https://asu.example/api/material-download?source=https://example.com/file.pdf' }), undefined);
});

test('resolveDocumentItems generates structured fallback IDs and clean document titles', () => {
  const multiMaterial = {
    id: 'mat-bundle',
    title: 'Anatomy Lab Handouts',
    documents: [
      { url: 'https://example.com/doc1.pdf' },
      { url: 'https://example.com/doc2.pdf', title: 'Upper Limb' }
    ]
  };
  const resolved = resolveDocumentItems(multiMaterial);
  assert.equal(resolved[0].id, 'doc_1');
  assert.equal(resolved[0].title, 'Document 1');
  assert.equal(resolved[1].id, 'doc_2');
  assert.equal(resolved[1].title, 'Upper Limb');

  const singleMaterial = {
    id: 'mat-single',
    title: 'Physiology Lecture',
    documents: [
      { url: 'https://example.com/doc.pdf' }
    ]
  };
  const singleResolved = resolveDocumentItems(singleMaterial);
  assert.equal(singleResolved[0].id, 'doc_1');
  assert.equal(singleResolved[0].title, 'Physiology Lecture');
});

test('isPdfDocument and getDocumentViewerType classify R2 PDFs and Drive embeds accurately', () => {
  const r2Pdf = `https://asumed.eduvour.com/materials/sha256/${'c'.repeat(64)}.pdf`;
  const r2Image = `https://asumed.eduvour.com/materials/sha256/${'c'.repeat(64)}.png`;
  const driveFile = 'https://drive.google.com/file/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs/view';
  const driveFolder = 'https://drive.google.com/drive/folders/batch-123';
  const localBlob = 'blob:http://localhost:4321/1234-5678';
  const directPdf = 'https://example.com/lecture_notes.pdf?token=xyz';
  const directImage = 'https://example.com/histology.jpg';

  // isPdfDocument
  assert.equal(isPdfDocument(r2Pdf), true);
  assert.equal(isPdfDocument(directPdf), true);
  assert.equal(isPdfDocument(localBlob), true);
  assert.equal(isPdfDocument(driveFile), false);
  assert.equal(isPdfDocument(r2Image), false);
  assert.equal(isPdfDocument(driveFolder), false);
  assert.equal(isPdfDocument(''), false);

  // getDocumentViewerType
  assert.equal(getDocumentViewerType(r2Pdf), 'pdf');
  assert.equal(getDocumentViewerType(directPdf), 'pdf');
  assert.equal(getDocumentViewerType(localBlob), 'pdf');
  assert.equal(getDocumentViewerType(driveFile), 'iframe');
  assert.equal(getDocumentViewerType(r2Image), 'image');
  assert.equal(getDocumentViewerType(directImage), 'image');
  assert.equal(getDocumentViewerType(driveFolder), 'none');
});



test('practical descriptions and collection membership survive Firestore conversion and study entries', async () => {
  const { materialConverter } = await import('../src/firebase/schema.ts');
  const { studyEntries, materialStudyPath } = await import('../src/utils/studyContent.ts');
  const material = { id: 'slides', title: 'Respiratory microscopy', year: 2, type: 'other', category: 'practical', tags: [],
    moduleId: 'resp', subject: 'Histology', lessonId: 'practical', practicalImageCollection: 'slides', url: 'https://example.org/image.jpg',
    documents: [{ id: 'club', title: 'Club cell', url: 'https://example.org/image.jpg', mimeType: 'image/jpeg', description: 'Apical secretory granules.', altText: 'Club cell by TEM', sourceUrls: ['https://example.org/reference'] }] };
  const converted = materialConverter.fromFirestore({ id: material.id, data: () => materialConverter.toFirestore(material) });
  assert.equal(converted.practicalImageCollection, 'slides');
  const { practicalFolderImages } = await import('../src/utils/practicalImages.ts');
  const lesson = { id: 'practical', moduleId: 'resp', subject: 'Histology', title: 'Practical', order: 90, active: true, practicalImageFolders: [{ id: 'slides', title: 'Slides' }] };
  converted.practicalImageFolderId = 'slides';
  assert.equal(studyEntries([converted]).length, 0);
  const entry = practicalFolderImages([converted], lesson, 'slides')[0];
  assert.equal(entry.description, material.documents[0].description);
  assert.equal(entry.altText, 'Club cell by TEM');
  assert.deepEqual(entry.sourceUrls, material.documents[0].sourceUrls);
  assert.match(materialStudyPath(converted, [lesson]), /^\/module\/resp\/histology\/lesson\/practical\/images\/slides\?image=/);
});


test('only immutable hosted HTML embeds as an interactive document', async () => {
  const url = `https://asumed.eduvour.com/materials/sha256/${'d'.repeat(64)}.html?v=${'d'.repeat(64)}`;
  assert.equal(isHostedHtmlDocument(url), true);
  assert.equal(getDocumentEmbedUrl(url), url);
  assert.equal(getDocumentViewerType(url), 'iframe');
  assert.equal(isEmbeddableDocument(url), true);
  assert.equal(getDocumentDownloadUrl(url, 'quiz', 'html'), url);
  for (const other of ['https://example.org/quiz.html', url.replace('asumed.eduvour.com', 'asumed.eduvour.com.evil.test'), url + '&redirect=elsewhere']) {
    assert.equal(isHostedHtmlDocument(other), false);
    assert.equal(getDocumentEmbedUrl(other), null);
  }
  const { studyEntries } = await import('../src/utils/studyContent.ts');
  const entries = studyEntries([{ id: 'quiz', title: 'Quiz', type: 'other', year: 2, tags: [], url, documents: [{ id: 'html', title: 'Quiz', url, mimeType: 'text/html' }] }]);
  assert.equal(entries[0].tab, 'interactive');
  assert.equal(entries[0].embedUrl, url);
});


test('interactive downloads use the browser CORS path and reject non-HTML responses', async () => {
  const { fetchInteractiveDocument } = await import('../src/scripts/study/interactiveDownload.ts');
  const url = `https://asumed.eduvour.com/materials/sha256/${'e'.repeat(64)}.html`;
  const blob = await fetchInteractiveDocument(url, async (request, options) => {
    assert.equal(request, url); assert.equal(options.credentials, 'omit'); assert.equal(options.redirect, 'error');
    return new Response('<html>Quiz</html>', { headers: { 'Content-Type': 'text/html' } });
  });
  assert.equal(await blob.text(), '<html>Quiz</html>');
  await assert.rejects(fetchInteractiveDocument(url, async () => new Response('Challenge', { status: 403 })), /unavailable/);
  await assert.rejects(fetchInteractiveDocument('https://example.org/file.html'), /Unsupported/);
});
