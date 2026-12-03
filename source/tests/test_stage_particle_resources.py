import tempfile,unittest
from pathlib import Path
from stage_release import stage


class ParticleResourceStagingTests(unittest.TestCase):
    def test_noise_tables_are_staged_but_diagnostic_json_is_not(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'source';source.mkdir();target=root/'staged'
            (source/'worker.py').write_text('')
            (source/'particle_noise_tables.json').write_text('{"tables":[]}')
            (source/'VALIDATION.json').write_text('{"historical":true}')
            stage(source,target)
            self.assertEqual((target/'particle_noise_tables.json').read_bytes(),(source/'particle_noise_tables.json').read_bytes())
            self.assertFalse((target/'VALIDATION.json').exists())

    def test_capture_utility_and_instructions_are_staged_without_private_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'source';source.mkdir();target=root/'staged'
            (source/'particle_noise_tables.json').write_text('{"tables":[]}')
            diagnostics=source/'diagnostics';diagnostics.mkdir()
            (diagnostics/'sourceblendmaker_capture.py').write_text('def capture(): pass\n')
            (diagnostics/'README.txt').write_text('Manual capture instructions')
            (diagnostics/'private-session.json').write_text('{"private":true}')
            stage(source,target)
            for name in ('sourceblendmaker_capture.py','README.txt'):
                self.assertEqual((target/'diagnostics'/name).read_bytes(),(diagnostics/name).read_bytes())
            self.assertFalse((target/'diagnostics/private-session.json').exists())


if __name__=='__main__':unittest.main()
