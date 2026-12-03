#!/usr/bin/env node
/**
 * Migration Script: Seed Year 2 Cardiovascular System (CVS) module and
 * normalize Year 2 chronological module order in Cloud Firestore.
 *
 * Configures:
 * 1. `year2-blood`:       order: 1, active: false
 * 2. `year2-respiratory`: order: 2, active: false
 * 3. `year2-cvs` (MED203): order: 3, active: true (default Year 2 landing), icon: 'heart', color: 'rose'
 * 4. Increments `materials_version/current` once in the same atomic commit batch (skipped if no fields changed).
 *
 * Usage:
 *   node scripts/seed-cvs-module.mjs --dry-run
 *   node scripts/seed-cvs-module.mjs
 */

import { createSign } from 'crypto';
import { readFileSync, existsSync, readdirSync } from 'fs';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const DRY_RUN = process.argv.includes('--dry-run');

const CVS_MODULE = {
  id: 'year2-cvs',
  code: 'MED203',
  title: 'Cardiovascular System',
  titleAr: 'موديول القلب والأوعية الدموية (CVS)',
  year: 2,
  semester: 1,
  active: true,
  order: 3,
  icon: 'heart',
  color: 'rose',
  subjects: [
    'Anatomy',
    'Histology',
    'Physiology',
    'Biochemistry',
    'Pathology',
    'Pharmacology',
    'Microbiology',
    'Parasitology',
    'Clinical Lectures'
  ],
  description:
    'Anatomy, histology, physiology, biochemistry, pathology, pharmacology, microbiology, parasitology, and clinical aspects of the cardiovascular system.',
  descriptionAr:
    'تشريح، هستولوجي، فسيولوجي، كيمياء حيوية، باثولوجي، فارما، ميكروبيولوجي، طفيليات، ومحاضرات إكلينيكية للقلب والأوعية الدموية.'
};

const YEAR2_STATUS_UPDATES = [
  { id: 'year2-blood', fields: { order: 1, active: false } },
  { id: 'year2-respiratory', fields: { order: 2, active: false } }
];

function getServiceAccount() {
  if (process.env.GOOGLE_APPLICATION_CREDENTIALS && existsSync(process.env.GOOGLE_APPLICATION_CREDENTIALS)) {
    return JSON.parse(readFileSync(process.env.GOOGLE_APPLICATION_CREDENTIALS, 'utf8'));
  }
  const rootDir = resolve(__dirname, '..');
  const defaultAdmin = resolve(rootDir, 'firebaseadmin.json');
  if (existsSync(defaultAdmin)) {
    return JSON.parse(readFileSync(defaultAdmin, 'utf8'));
  }
  const files = readdirSync(rootDir);
  const saFile = files.find((f) => f.startsWith('medmaterials-firebase-adminsdk-') && f.endsWith('.json'));
  if (saFile) {
    return JSON.parse(readFileSync(resolve(rootDir, saFile), 'utf8'));
  }
  return null;
}

async function getAdminAccessToken(sa) {
  const now = Math.floor(Date.now() / 1000);
  const header = Buffer.from(JSON.stringify({ alg: 'RS256', typ: 'JWT' })).toString('base64url');
  const claim = Buffer.from(
    JSON.stringify({
      iss: sa.client_email,
      scope: 'https://www.googleapis.com/auth/datastore',
      aud: 'https://oauth2.googleapis.com/token',
      exp: now + 3600,
      iat: now
    })
  ).toString('base64url');

  const sign = createSign('RSA-SHA256');
  sign.update(`${header}.${claim}`);
  const signature = sign.sign(sa.private_key, 'base64url');
  const jwt = `${header}.${claim}.${signature}`;

  const tokenRes = await fetch('https://oauth2.googleapis.com/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer',
      assertion: jwt
    })
  });

  if (!tokenRes.ok) {
    throw new Error(`OAuth token request failed (${tokenRes.status}): ${await tokenRes.text()}`);
  }
  const { access_token } = await tokenRes.json();
  return access_token;
}

function toFirestoreValue(val) {
  if (val === null || val === undefined) return { nullValue: null };
  if (typeof val === 'boolean') return { booleanValue: val };
  if (typeof val === 'number') {
    return Number.isInteger(val) ? { integerValue: String(val) } : { doubleValue: val };
  }
  if (typeof val === 'string') return { stringValue: val };
  if (Array.isArray(val)) {
    return { arrayValue: { values: val.map(toFirestoreValue) } };
  }
  if (typeof val === 'object') {
    const fields = {};
    for (const [k, v] of Object.entries(val)) {
      if (v !== undefined) fields[k] = toFirestoreValue(v);
    }
    return { mapValue: { fields } };
  }
  return { stringValue: String(val) };
}

function fromFirestoreValue(v) {
  if (!v || typeof v !== 'object') return undefined;
  if ('nullValue' in v) return null;
  if ('booleanValue' in v) return v.booleanValue;
  if ('integerValue' in v) return Number(v.integerValue);
  if ('doubleValue' in v) return Number(v.doubleValue);
  if ('stringValue' in v) return v.stringValue;
  if ('arrayValue' in v) return (v.arrayValue.values || []).map(fromFirestoreValue);
  if ('mapValue' in v) {
    const out = {};
    for (const [k, val] of Object.entries(v.mapValue.fields || {})) {
      out[k] = fromFirestoreValue(val);
    }
    return out;
  }
  return undefined;
}

function fromFirestoreDoc(doc) {
  const out = {};
  for (const [k, v] of Object.entries(doc.fields || {})) {
    out[k] = fromFirestoreValue(v);
  }
  return out;
}

function toFirestoreFields(data) {
  const fields = {};
  for (const [k, v] of Object.entries(data)) {
    if (v !== undefined) fields[k] = toFirestoreValue(v);
  }
  return fields;
}

async function getDoc(accessToken, projectId, collectionName, docId) {
  const url = `https://firestore.googleapis.com/v1/projects/${projectId}/databases/(default)/documents/${collectionName}/${docId}`;
  const res = await fetch(url, {
    headers: { Authorization: `Bearer ${accessToken}` }
  });
  if (res.status === 404) return null;
  if (!res.ok) {
    throw new Error(`Failed to read ${collectionName}/${docId} (${res.status}): ${await res.text()}`);
  }
  return fromFirestoreDoc(await res.json());
}

function fieldsChanged(existing, targetFields) {
  if (!existing) return true;
  for (const [k, v] of Object.entries(targetFields)) {
    if (JSON.stringify(existing[k]) !== JSON.stringify(v)) {
      return true;
    }
  }
  return false;
}

async function main() {
  const sa = getServiceAccount();
  if (!sa) {
    throw new Error('No Firebase service account found (set GOOGLE_APPLICATION_CREDENTIALS or place firebaseadmin.json at repo root).');
  }

  const projectId = sa.project_id;
  const docPrefix = `projects/${projectId}/databases/(default)/documents`;
  const accessToken = await getAdminAccessToken(sa);

  // Targeted reads only (3 module documents; zero collection scans)
  const [bloodDoc, respDoc, cvsDoc] = await Promise.all([
    getDoc(accessToken, projectId, 'modules', 'year2-blood'),
    getDoc(accessToken, projectId, 'modules', 'year2-respiratory'),
    getDoc(accessToken, projectId, 'modules', 'year2-cvs')
  ]);

  const existingById = {
    'year2-blood': bloodDoc,
    'year2-respiratory': respDoc,
    'year2-cvs': cvsDoc
  };

  const writes = [];
  const summary = [];

  for (const { id, fields } of YEAR2_STATUS_UPDATES) {
    const existing = existingById[id];
    if (!existing) {
      throw new Error(`Expected existing module modules/${id} was not found in Firestore.`);
    }
    if (fieldsChanged(existing, fields)) {
      writes.push({
        update: {
          name: `${docPrefix}/modules/${id}`,
          fields: toFirestoreFields(fields)
        },
        updateMask: { fieldPaths: Object.keys(fields) }
      });
      summary.push(`UPDATE modules/${id}: order ${existing.order} -> ${fields.order}, active ${existing.active} -> ${fields.active}`);
    } else {
      summary.push(`SKIP   modules/${id}: already order=${fields.order}, active=${fields.active}`);
    }
  }

  if (fieldsChanged(cvsDoc, CVS_MODULE)) {
    writes.push({
      update: {
        name: `${docPrefix}/modules/${CVS_MODULE.id}`,
        fields: toFirestoreFields(CVS_MODULE)
      }
    });
    summary.push(`${cvsDoc ? 'UPDATE' : 'CREATE'} modules/${CVS_MODULE.id}: code=${CVS_MODULE.code}, order=${CVS_MODULE.order}, active=${CVS_MODULE.active}, icon=${CVS_MODULE.icon}, color=${CVS_MODULE.color}`);
  } else {
    summary.push(`SKIP   modules/${CVS_MODULE.id}: already up to date`);
  }

  for (const line of summary) {
    console.log(line);
  }

  if (writes.length === 0) {
    console.log('✓ All Year 2 module documents are already up to date; skipped writes and version bump.');
    return;
  }

  // Single version bump in the same atomic commit batch
  writes.push({
    transform: {
      document: `${docPrefix}/materials_version/current`,
      fieldTransforms: [
        { fieldPath: 'version', increment: { integerValue: '1' } },
        { fieldPath: 'updatedAt', setToServerValue: 'REQUEST_TIME' }
      ]
    }
  });

  if (DRY_RUN) {
    console.log(`\n[Dry Run] Would commit ${writes.length} batched write(s) (including 1x materials_version/current bump). No changes applied.`);
    return;
  }

  const commitUrl = `https://firestore.googleapis.com/v1/${docPrefix}:commit`;
  const commitRes = await fetch(commitUrl, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${accessToken}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ writes })
  });

  if (!commitRes.ok) {
    throw new Error(`Batch commit failed (${commitRes.status}): ${await commitRes.text()}`);
  }

  console.log(`\n✓ Committed ${writes.length - 1} module write(s) + 1x materials_version/current increment in a single atomic batch.`);
}

main().catch((err) => {
  console.error('[seed-cvs-module] Error:', err.message || err);
  process.exit(1);
});
