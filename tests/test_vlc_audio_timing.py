from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "SmartIPTV.py"

class AudioClockRegressionTests(unittest.TestCase):
    def _main_vlc_block(self):
        text = SOURCE.read_text(encoding="utf-8-sig")
        start = text.index("def _make_vlc_instance(with_hw: bool):")
        end = text.index("self._make_vlc_instance = _make_vlc_instance", start)
        return text[start:end]

    def test_main_vlc_does_not_bind_pts_jitter_to_display_refresh(self):
        active_lines = [line.split("#", 1)[0] for line in self._main_vlc_block().splitlines()]
        self.assertFalse(any("--clock-jitter=" in line for line in active_lines))
        self.assertTrue(any("--network-caching=" in line for line in active_lines))
        self.assertTrue(any("--live-caching=" in line for line in active_lines))

    def test_timeshift_tcp_playback_does_not_use_subsegment_audio_buffer(self):
        text = SOURCE.read_text(encoding="utf-8-sig")
        self.assertIn('_ts_cache_ms = max(10000, int(ref.config_data.get("settings", {}).get("cache", 3000)))', text)
        self.assertNotIn('media.add_option(":network-caching=300")', text)
        self.assertNotIn('media.add_option(":network-caching=3000")', text)

    def test_directsound_remains_selected_and_forces_pcm16(self):
        args_block = self._main_vlc_block()
        self.assertIn('base_args.append("--aout=directsound")', args_block)
        self.assertIn('base_args.append("--no-directx-audio-float32")', args_block)
        self.assertNotIn('base_args.append("--aout=wasapi")', args_block)
        self.assertNotIn('base_args.append("--aout=mmdevice")', args_block)

if __name__ == "__main__":
    unittest.main(verbosity=2)
