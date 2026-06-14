import json
from datetime import datetime

from cryptography.fernet import Fernet

from app import app
from app.models.endpoint import Endpoint
from app.utils.misc import log_query
from app.utils.session import generate_key, valid_user_session

JAPAN_PREFS = 'uG7IBICwK7FgMJNpUawp2tKDb1Omuv_euy-cJHVZ' \
  + 'BSydthgwxRFIHxiVA8qUGavKaDXyiM5uNuPIjKbEAW-zB_vzNXWVaafFhW7k2' \
  + 'fO2_mS5e5eK41XXWwiViTz2VVmGWje0UgQwwVPe1A7aH0s10FgARsd2xl5nlg' \
  + 'RLHT2krPUw-iLQ5uHZSnYXFuF4caYemWcj4vqB2ocHkt-aqn04jgnnlWWME_K' \
  + '9ySWdWmPyS66HtLt1tCwc_-xGZklvbHw=='


def test_generate_user_keys():
    key = generate_key()
    assert Fernet(key)
    assert generate_key() != key


def test_valid_session(client):
    assert not valid_user_session({'key': '', 'config': {}})
    with client.session_transaction() as session:
        assert valid_user_session(session)


def test_valid_translation_keys(client):
    valid_lang_keys = [_['value'] for _ in app.config['LANGUAGES']]
    en_keys = app.config['TRANSLATIONS']['lang_en'].keys()
    for translation_key in app.config['TRANSLATIONS']:
        # Ensure the translation is using a valid language value
        assert translation_key in valid_lang_keys

        # Ensure all translations match the same size/content of the original
        # English translation
        assert app.config['TRANSLATIONS'][translation_key].keys() == en_keys


def test_query_decryption(client):
    # FIXME: Handle decryption errors in search.py and rewrite test
    # This previously was used to test swapping decryption keys between
    # queries. While this worked in theory and usually didn't cause problems,
    # they were tied to session IDs and those are really unreliable (meaning
    # that occasionally page navigation would break).
    rv = client.get('/')
    cookie = rv.headers['Set-Cookie']

    rv = client.get(f'/{Endpoint.search}?q=test+1', headers={'Cookie': cookie})
    assert rv._status_code == 200

    with client.session_transaction() as session:
        assert valid_user_session(session)

    rv = client.get(f'/{Endpoint.search}?q=test+2', headers={'Cookie': cookie})
    assert rv._status_code == 200

    with client.session_transaction() as session:
        assert valid_user_session(session)


def test_prefs_url(client):
    base_url = f'/{Endpoint.search}?q=wikipedia'
    rv = client.get(base_url)
    assert rv._status_code == 200
    assert b'wikipedia.org' in rv.data
    assert b'ja.wikipedia.org' not in rv.data

    rv = client.get(f'{base_url}&preferences={JAPAN_PREFS}')
    assert rv._status_code == 200
    assert b'ja.wikipedia.org' in rv.data


def test_query_log_disabled_by_default(monkeypatch, tmp_path):
    log_path = tmp_path / 'query_log.jsonl'
    monkeypatch.delenv('WHOOGLE_QUERY_LOG', raising=False)
    monkeypatch.setenv('WHOOGLE_QUERY_LOG_PATH', str(log_path))

    log_query('a private search')

    # Nothing should be written unless the feature is explicitly enabled
    assert not log_path.exists()


def test_query_log_writes_jsonl(monkeypatch, tmp_path):
    log_path = tmp_path / 'query_log.jsonl'
    monkeypatch.setenv('WHOOGLE_QUERY_LOG', '1')
    monkeypatch.setenv('WHOOGLE_QUERY_LOG_PATH', str(log_path))

    log_query('hello world')

    lines = log_path.read_text(encoding='utf-8').splitlines()
    assert len(lines) == 1

    entry = json.loads(lines[0])
    assert entry['query'] == 'hello world'
    # Timestamp must be a valid ISO 8601 string
    assert datetime.fromisoformat(entry['timestamp'])
    # Privacy guarantee: only timestamp + query, never IP or other metadata
    assert set(entry.keys()) == {'timestamp', 'query'}


def test_query_log_preserves_unicode(monkeypatch, tmp_path):
    log_path = tmp_path / 'query_log.jsonl'
    monkeypatch.setenv('WHOOGLE_QUERY_LOG', '1')
    monkeypatch.setenv('WHOOGLE_QUERY_LOG_PATH', str(log_path))

    log_query('隐私搜索')

    entry = json.loads(log_path.read_text(encoding='utf-8').splitlines()[0])
    assert entry['query'] == '隐私搜索'


def test_query_log_appends_and_skips_blank(monkeypatch, tmp_path):
    log_path = tmp_path / 'query_log.jsonl'
    monkeypatch.setenv('WHOOGLE_QUERY_LOG', '1')
    monkeypatch.setenv('WHOOGLE_QUERY_LOG_PATH', str(log_path))

    log_query('first')
    log_query('   ')   # whitespace-only -> skipped
    log_query('')      # empty -> skipped
    log_query('second')

    lines = log_path.read_text(encoding='utf-8').splitlines()
    assert [json.loads(line)['query'] for line in lines] == ['first', 'second']


def test_query_log_rotation(monkeypatch, tmp_path):
    log_path = tmp_path / 'query_log.jsonl'
    monkeypatch.setenv('WHOOGLE_QUERY_LOG', '1')
    monkeypatch.setenv('WHOOGLE_QUERY_LOG_PATH', str(log_path))
    # Force rotation once the file exceeds a tiny size cap
    monkeypatch.setenv('WHOOGLE_QUERY_LOG_MAX_BYTES', '10')

    log_query('first entry well over ten bytes')
    # File now exceeds the cap, so the next write rotates it to ".1"
    log_query('second entry')

    backup = tmp_path / 'query_log.jsonl.1'
    assert backup.exists()

    backup_entry = json.loads(backup.read_text(encoding='utf-8').splitlines()[0])
    assert backup_entry['query'] == 'first entry well over ten bytes'

    current_entry = json.loads(log_path.read_text(encoding='utf-8').splitlines()[0])
    assert current_entry['query'] == 'second entry'

