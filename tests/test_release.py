import ast
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'SmartIPTV.py').read_text(encoding='utf-8')
TREE = ast.parse(SOURCE)

class Signal:
    def __init__(self): self.values = []
    def emit(self, *args): self.values.append(args)

class ReleaseTests(unittest.TestCase):
    def poster_class(self, request):
        node = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
                    and n.name == 'TMDBPosterFetcher')
        namespace = dict(QObject=object, pyqtSignal=lambda *a: Signal(),
                         os=os, requests=request)
        exec(compile(ast.Module(body=[node],type_ignores=[]),
                     '<poster class>', 'exec'), namespace)
        cls = namespace['TMDBPosterFetcher']
        return cls

    def test_application_compiles(self):
        compile(SOURCE, 'SmartIPTV.py', 'exec')

    def test_no_default_playback_sites(self):
        node = next(n for n in TREE.body if isinstance(n, ast.Assign)
                    and any(isinstance(k,ast.Name) and k.id=='DEFAULT_BROWSER_SITES'
                            for k in n.targets))
        self.assertEqual(ast.literal_eval(node.value), [])

    def test_no_key_means_no_request(self):
        calls = []
        def forbidden(*args, **kwargs):
            calls.append((args, kwargs))
            raise AssertionError('Network called without a configured key')
        cls = self.poster_class(SimpleNamespace(get=forbidden))
        with patch.dict(os.environ, {'TMDB_API_KEY':''}):
            obj = cls('Fixture')
            obj.run()
        self.assertEqual(calls, [])
        self.assertEqual(obj.not_found.values, [()])

    def test_explicit_and_environment_key_and_tls(self):
        calls = []
        def request(url, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(json=lambda: {'results': []})
        cls = self.poster_class(SimpleNamespace(get=request))
        with patch.dict(os.environ, {'TMDB_API_KEY':'test-environment-key'}):
            a = cls('Fixture', api_key='test-explicit-key')
            a.run()
            b = cls('Fixture', is_series=True)
            b.run()
        self.assertEqual([x['params']['api_key'] for x in calls],
                         ['test-explicit-key','test-environment-key','test-environment-key'])
        self.assertTrue(all(x['verify'] is True for x in calls))

if __name__ == '__main__':
    unittest.main()
