import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import wrapped


class ProjectNameTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        home = patch.object(wrapped, 'HOME', str(self.home))
        home.start()
        self.addCleanup(home.stop)

    def test_siblings_in_a_nested_collection(self):
        base = self.home / 'Desktop' / 'languages' / 'python'
        for name in ('api', 'worker'):
            repo = base / name
            (repo / '.git').mkdir(parents=True)
            (repo / 'src').mkdir()
            self.assertEqual(wrapped.project_name(str(repo / 'src')), name)

    def test_nested_repository_with_git_file(self):
        parent = self.home / 'projects' / 'app'
        (parent / '.git').mkdir(parents=True)
        child = parent / 'modules' / 'parser'
        (child / 'tests').mkdir(parents=True)
        (child / '.git').touch()
        self.assertEqual(wrapped.project_name(str(child / 'tests')), 'parser')

    def test_moved_project_and_plain_directory(self):
        old = self.home / 'Desktop' / 'archive' / 'editor'
        current = self.home / 'projects' / 'editor'
        (current / '.git').mkdir(parents=True)
        self.assertEqual(wrapped.project_name(str(old) + '/'), 'editor')
        self.assertEqual(wrapped.project_name(str(current)), 'editor')
        plain = self.home / 'Desktop' / 'courses' / 'math'
        plain.mkdir(parents=True)
        self.assertEqual(wrapped.project_name(str(plain)), 'math')

    def test_session_can_enter_another_repository(self):
        start = self.home / 'team'
        repo = start / 'editor'
        (repo / '.git').mkdir(parents=True)
        self.assertEqual(wrapped.project_name(str(repo / 'tests'), str(start)), 'editor')

    def test_claude_subdirectories_and_unassigned_activity(self):
        project = self.home / 'Desktop' / 'courses' / 'math'
        scratch = self.home / 'Documents' / 'Codex' / 'chat'

        def event(sid, minute, folder, tokens=0):
            msg = {'content': 'hello'}
            if tokens:
                msg.update(model='test', usage={'input_tokens': tokens})
            return json.dumps(dict(type='assistant' if tokens else 'user', uuid=str(minute),
                                   sessionId=sid, cwd=str(folder), message=msg,
                                   timestamp=f'2026-01-01T10:0{minute}:00Z'))

        rows = [event('one', 2, project / 'notes'), event('one', 1, project),
                event('one', 3, project / 'notes', 20), event('two', 4, scratch, 30)]
        (self.home / 'history.jsonl').write_text('\n'.join(rows), encoding='utf-8')
        data = wrapped.build(SimpleNamespace(claude_dir=str(self.home), jobs=1, no_claude=False,
                                             no_codex=True, no_antigravity=True, since=None, until=None))
        self.assertEqual(data['projects'], [['math', 20, 2, 1]])
        self.assertEqual(data['project_count'], 1)
        self.assertEqual(data['tokens']['total'], 50)

    def test_special_directories(self):
        for path, expected in [
            ('', '~'),
            ('arcadias/src', 'arcadia'),
            ('Documents/Codex/2026-01-01/chat', 'без папки'),
            ('.codex/worktrees/1234/editor/src', 'editor'),
            ('Desktop/team/editor/.claude/worktrees/branch/src', 'editor'),
        ]:
            with self.subTest(path=path):
                self.assertEqual(wrapped.project_name(str(self.home / path)), expected)


if __name__ == '__main__':
    unittest.main()
