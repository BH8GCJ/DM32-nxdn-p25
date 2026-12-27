import ast
import importlib.util
import inspect
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location('build_current', Path(__file__).parents[1] / 'tools/build_current.py')
build_current = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_current)


class BuildTreeGuards(unittest.TestCase):
    def test_refuses_nonempty_directory_without_initializing_git(self):
        with TemporaryDirectory() as directory:
            tree = Path(directory)
            existing = tree / 'backup.txt'
            existing.write_text('keep this file', encoding='utf-8')
            with patch.object(build_current, 'run') as run:
                run.side_effect = AssertionError('Git ran in a nonempty directory')
                with self.assertRaisesRegex(SystemExit, 'not empty'):
                    build_current.prepare(tree)
                run.assert_not_called()
            self.assertEqual(existing.read_text(encoding='utf-8'), 'keep this file')
            self.assertFalse((tree / '.git').exists())

    def test_scan_rooms_patch_order_precedes_catalog_sync(self):
        body = ast.parse(inspect.getsource(build_current.prepare))
        applied = sorted((node.lineno, node.args[1].value)
                         for node in ast.walk(body)
                         if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                         and node.func.id == 'git_apply' and len(node.args) > 1
                         and isinstance(node.args[1], ast.Constant))
        positions = {name: line for line, name in applied}
        chain = ('receive-tools-usability.patch', 'upstream-scan-sync.patch',
                 'ysf-rooms-sync.patch', 'scan-wx-memory-budget.patch')
        lines = [positions[name] for name in chain]
        self.assertEqual(lines, sorted(lines))
        catalog_loop = next(node.lineno for node in ast.walk(body)
                            if isinstance(node, ast.For) and isinstance(node.target, ast.Name)
                            and node.target.id == 'lang')
        self.assertLess(lines[-1], catalog_loop)
        for name in chain:
            self.assertTrue((build_current.PATCH_DIR / name).is_file(), name)
        bench = 'p25-bench-tsbk-api.patch'
        self.assertLess(positions['p25-trunk-follow-patch-simulselect.patch'], positions[bench])
        self.assertLess(positions[bench], catalog_loop)
        self.assertTrue((build_current.PATCH_DIR / bench).is_file())

    def test_satellite_aprs_author_followups_precede_catalog_sync(self):
        body = ast.parse(inspect.getsource(build_current.prepare))
        applied = sorted((node.lineno, node.args[1].value)
                         for node in ast.walk(body)
                         if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                         and node.func.id == 'git_apply' and len(node.args) > 1
                         and isinstance(node.args[1], ast.Constant))
        chain = ('auto-dtmf.patch', 'satellite-followups-20261226.patch',
                 'aprs-followups-compression-20261226.patch', 'author-followups-20261226.patch')
        positions = {name: line for line, name in applied}
        lines = [positions[name] for name in chain]
        self.assertEqual(lines, sorted(lines))
        catalog_loop = next(node.lineno for node in ast.walk(body)
                            if isinstance(node, ast.For) and isinstance(node.target, ast.Name)
                            and node.target.id == 'lang')
        self.assertLess(lines[-1], catalog_loop)
        for name in chain:
            self.assertEqual(sum(value == name for _, value in applied), 1, name)
            self.assertTrue((build_current.PATCH_DIR / name).is_file(), name)

    def test_aprs_utf8_fix_applies_after_ui_submenus(self):
        body = ast.parse(inspect.getsource(build_current.prepare))
        applied = [(node.lineno, node.func.id, node.args[1].value)
                   for node in ast.walk(body)
                   if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                   and node.func.id in ('git_apply', 'gnu_patch') and len(node.args) > 1
                   and isinstance(node.args[1], ast.Constant)]
        positions = {name: line for line, _, name in applied}
        name = 'aprs-message-utf8.patch'
        self.assertEqual(sum(value == name for _, _, value in applied), 1)
        self.assertLess(positions['aprs-ui-submenus.patch'], positions[name])
        self.assertLess(positions[name], positions['author-followups-20261226.patch'])
        self.assertTrue((build_current.PATCH_DIR / name).is_file())
        workflow = (build_current.ROOT / '.github/workflows/firmware.yml').read_text(encoding='utf-8')
        self.assertIn('uiFlowTest uiFlowTestZh uiFlowTestReplay', workflow)

    def test_release_notes_describe_the_committed_fix(self):
        workflow = (build_current.ROOT / '.github/workflows/firmware.yml').read_text(encoding='utf-8')
        self.assertIn('git log -1 --format=\'%B\' "$GITHUB_SHA"', workflow)
        self.assertIn('SUBJECT="$(git log -1 --format=\'%s\' "$GITHUB_SHA")"', workflow)
        self.assertIn('--title "${TITLE:-$SUBJECT ($VERSION)}"', workflow)
        self.assertNotIn('Highlights: Chinese pinyin input', workflow)

    def test_profiles_reconstruct_one_complete_source_tree(self):
        profiles = ((), ('--with', 'satellite'), ('--no-dstar',),
                    ('--variant', 'multimode'), ('--variant', 'dmr-fm'))
        for args in profiles:
            with self.subTest(args=args), \
                    patch('sys.argv', ['build_current.py', *args]), \
                    patch.object(build_current, 'check_monitor_cw'), \
                    patch.object(build_current, 'apply_font_editor_extras'), \
                    patch.object(build_current, 'prepare') as prepare, \
                    patch.object(build_current, 'out', return_value='test'), \
                    patch.object(build_current, 'run') as run:
                build_current.main()
                prepare.assert_called_once()
                self.assertIs(prepare.call_args.args[1], True)
                flags = set(run.call_args.args)
                self.assertIn('CONFIG_DSTAR=' + ('y' if not args else 'n'), flags)
                if args == ('--with', 'satellite'):
                    self.assertIn('CONFIG_M17=n', flags)
                    self.assertIn('CONFIG_SATELLITE_TLE=y', flags)

    def test_followup_gallery_is_persistent(self):
        gallery = build_current.ROOT / 'integration/followups-gallery/docs/ux/screens/240x320'
        for screen in ('home_dmr_big_caller', 'aprs_compression'):
            image = gallery / (screen + '.png')
            with self.subTest(screen=screen):
                self.assertTrue(image.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))

    def test_rooms_gallery_is_persistent(self):
        gallery = build_current.ROOT / 'integration/rooms-gallery/docs/ux/screens'
        for geometry in ('128x64', '160x120i5', '240x320'):
            for screen in ('ysf_wiresx', 'ysf_rooms', 'ysf_room_search'):
                image = gallery / geometry / (screen + '.png')
                with self.subTest(geometry=geometry, screen=screen):
                    self.assertTrue(image.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))


if __name__ == '__main__':
    unittest.main()
