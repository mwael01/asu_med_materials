"""Prepare and publish reviewed question banks and local images to ASU Med."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import sys
import tempfile
import unicodedata
from pathlib import Path
from urllib.request import Request, urlopen


def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(source, directory):
    from PIL import Image

    assets = {}
    seen = {}
    banks = []
    destinations = set()

    def choice(item):
        text = item.get('text', '').strip()
        result = {'text': text} if text else {}
        if item.get('image'):
            path = (directory / item['image']).resolve()
            if not path.is_relative_to(directory) or path.stat().st_size > 10_000_000:
                raise ValueError(f'Invalid image path or size: {path.name}')
            with Image.open(path) as image:
                extensions = {'JPEG': ('.jpg', 'image/jpeg'), 'PNG': ('.png', 'image/png'), 'WEBP': ('.webp', 'image/webp')}
                if image.format not in extensions:
                    raise ValueError(f'Unsupported image: {path.name}')
                extension, mime = extensions[image.format]
                image.verify()
            data = path.read_bytes()
            key = digest(data)
            assets.setdefault(key, (data, extension, mime))
            result['image'] = key
        if not result:
            raise ValueError('Question prompt or choice is empty')
        return result

    def identity(item):
        return normalized(item.get('text', '')), item.get('image', '')

    for entry in source['banks']:
        module = entry['moduleId']
        lesson = entry.get('lessonId')
        bank = entry['id']
        destination = ('lessons', lesson) if lesson else ('modules', module)
        if not re.fullmatch(r'[a-z0-9-]+', bank) or not entry['title'].strip():
            raise ValueError(f'Invalid bank: {bank}')
        ref = (*destination, bank)
        if ref in destinations:
            raise ValueError(f'Repeated bank: {ref}')
        destinations.add(ref)
        questions = []
        for raw in entry['questions']:
            prompt = choice(raw)
            options = [choice(x) for x in raw['choices']]
            index = raw['answer']
            if type(index) is not int or len(options) < 2 or not 0 <= index < len(options):
                raise ValueError(f'Invalid answer in {bank}')
            keys = [identity(x) for x in options]
            if len(set(keys)) != len(keys):
                raise ValueError(f'Repeated options in {bank}')
            key = digest(json.dumps([identity(prompt), sorted(keys)], ensure_ascii=False).encode())
            placement = (*destination, key)
            if placement in seen:
                if seen[placement] != keys[index]:
                    raise ValueError(f'Conflicting answers for duplicate question {key[:12]}')
                continue
            seen[placement] = keys[index]
            question = {**prompt, 'id': key, 'choices': options, 'answer': index}
            if raw.get('explanation'):
                question['explanation'] = raw['explanation'].strip()
            if raw.get('source'):
                question['source'] = raw['source'].strip()
            questions.append(question)
        if questions:
            banks.append((destination, entry, questions))
    return banks, assets


def publish(banks, assets, new_lessons):
    from firebase_admin import firestore
    sys.path.insert(0, str(Path(__file__).parent / 'telegram-materials'))
    from telegram_materials.store import get_db, put_r2

    db = get_db()
    refs = {target: db.collection(target[0]).document(target[1]) for target, _, _ in banks}
    snapshots = {snapshot.reference: snapshot for snapshot in db.get_all(refs.values(), timeout=25)}
    existing = {}
    required_modules = {row['moduleId'] for row in new_lessons.values()}
    required_modules |= {entry['moduleId'] for _, entry, _ in banks if entry['id'].startswith('practical-')}
    module_refs = [db.collection('modules').document(module) for module in required_modules]
    public_modules = {snap.id: snap.to_dict() for snap in db.get_all(module_refs)} if module_refs else {}
    for target, ref in refs.items():
        snap = snapshots[ref]
        if not snap.exists:
            lesson = new_lessons.get(target[1]) if target[0] == 'lessons' else None
            if not lesson or lesson['subject'] not in (public_modules.get(lesson['moduleId']) or {}).get('subjects', []):
                raise ValueError(f'Unknown destination: {ref.path}')
            existing[target] = {}
            continue
        if target[0] == 'lessons' and snap.to_dict().get('active') is False:
            raise ValueError(f'Inactive destination: {ref.path}')
        existing[target] = {bank['id']: bank for bank in snap.to_dict().get('questionBanks', [])}
    for target, source, _ in banks:

        snapshot = snapshots[refs[target]]
        if target[0] == 'lessons' and (snapshot.to_dict() or new_lessons[target[1]])['moduleId'] != source['moduleId']:
            raise ValueError(f'Lesson does not belong to {source["moduleId"]}: {target[1]}')
        if source['id'].startswith('practical-'):
            subjects = (public_modules.get(source['moduleId']) or {}).get('subjects', [])
            if not source.get('subject') or source['subject'] not in subjects:
                raise ValueError(f'Practical bank needs a subject from {source["moduleId"]}: {source["id"]}')
    incoming = {(target, entry['id']) for target, entry, _ in banks}
    used = {}
    existing_asset_ids = {}
    for target, by_id in existing.items():
        ids = used.setdefault(target, set())
        for bank_id, ref in by_id.items():
            if (target, bank_id) not in incoming:
                url = ref['url']
                if url not in existing_asset_ids:
                    request = Request(url, headers={'User-Agent': 'ASUMedMaterials-Importer/1.0'})
                    with urlopen(request, timeout=15) as response:
                        existing_asset_ids[url] = {q['id'] for q in json.load(response)}
                ids.update(existing_asset_ids[url])

    image_urls = {}
    changed = {}
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)

        def upload(data, ext, mime):
            key = digest(data)
            path = directory / (key + ext)
            path.write_bytes(data)
            return put_r2(path, {'bytes': len(data), 'sha256': key, 'mime': mime})

        def attach_image(item):
            key = item.get('image')
            if not key:
                return
            if key not in image_urls:
                image_urls[key] = upload(*assets[key])
            item['image'] = image_urls[key]

        jobs = []
        for target, entry, questions in banks:
            questions = [q for q in questions if q['id'] not in used[target]]
            if not questions:
                continue
            for question in questions:
                attach_image(question)
                for option in question['choices']:
                    attach_image(option)
            content = json.dumps(questions, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode()
            jobs.append((target, entry, len(questions), content))

        unique = {digest(content): content for _, _, _, content in jobs}
        with ThreadPoolExecutor(max_workers=5) as pool:
            urls = dict(zip(unique, pool.map(lambda data: upload(data, '.json', 'application/json'), unique.values()), strict=True))
        for target, entry, count, content in jobs:
            metadata = {'id': entry['id'], 'title': entry['title'], 'count': count, 'url': urls[digest(content)]}
            if entry.get('source'):
                metadata['source'] = entry['source']
            for field in ('teacher', 'subject'):
                if entry.get(field):
                    metadata[field] = entry[field]
            if existing[target].get(entry['id']) != metadata:
                existing[target][entry['id']] = metadata
                changed[target] = existing[target]

    if changed:
        batch = db.batch()
        for target, metadata in changed.items():
            ref = refs[target]
            fields = {'questionBanks': list(metadata.values())}
            if snapshots[ref].exists:
                batch.update(ref, fields, db.write_option(last_update_time=snapshots[ref].update_time))
            else:
                batch.create(ref, {**new_lessons[target[1]], **fields})
        batch.set(db.collection('materials_version').document('current'), {
            'version': firestore.Increment(1), 'updatedAt': firestore.SERVER_TIMESTAMP,
        }, merge=True)
        batch.commit(timeout=45)
    print(f'{len(changed)} destinations updated. {len(image_urls)} distinct images verified in R2.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path)
    parser.add_argument('--apply', action='store_true', help='Upload to R2 and update the live catalogue')
    args = parser.parse_args()
    source = json.loads(args.export.read_text(encoding='utf-8-sig'))
    banks, assets = prepare(source, args.export.resolve().parent)
    if len({target for target, _, _ in banks}) > 450:
        raise ValueError('Split the import into batches with at most 450 destinations')
    print(f'{len(banks)} banks, {sum(len(questions) for _, _, questions in banks)} question placements, {len(assets)} distinct images.')
    if args.apply and banks:
        publish(banks, assets, {row["id"]: row for row in source.get("newLessons", [])})


if __name__ == '__main__':
    main()
