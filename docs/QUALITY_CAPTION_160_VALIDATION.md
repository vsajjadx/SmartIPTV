# 1.6.0 candidate validation status

The two feature modules are committed in this branch. Their application integration and subsequent test-driven changes are currently in the Windows development worktree `tv-1.6.0-candidate`; they have not yet been pushed. The installed 1.5.1 executable has not been replaced.

## Measured on Windows (local candidate, isolated profile)
- Previous full regression run: 116 tests and 28 subtests passed (exit 0).
- New targeted tests: 5 passed (exit 0), covering HLS variant and rendition parsing, pinned master delivery, preserving channel identity, caption timeline, continuous PCM timing including silence, and language persistence.
- Native VLC/FFmpeg HLS fixture: selected 180p -> 320×180; selected 360p -> 640×360. Two audio tracks reported, fresh timeshift buffer recorded (3 seconds), channel identity preserved. Both main and compact docks were captured. Exit 0. Changing quality recreates the capture session; previous retained media is not preserved across variant changes.
- Native speech fixture: cached Whisper large-v3-turbo on CUDA. Three displayed cues, including a partial utterance when enabling captions mid-speech. One upstream HTTP connection. Two complete speech cues observed at media positions 8.144 s and 13.984 s against scripted onsets 8 and 14 seconds; recognized cue starts 7.864 and 13.694 s. Display timing relative to the recognized intervals was +0.28 s and +0.29 s. Pause and rewind assertions passed; exit 0. Isolated NVIDIA ComputeCache cleanup emitted a locked-file warning at interpreter shutdown. These measurements do not establish perfect synchronization on all channels.

## Not verified or released
- Local translation model setup: initial official full-weight transfer failed; a pinned INT8 CTranslate2 data-only conversion transfer reached about 530 MB of its 622.6 MB model.bin before the remote connection stopped responding. No successful model hash validation, local installation, or translated live caption run is claimed.
- Latest follow-up changes (direct-play routing, worker cancellation and additional pre-roll context) were applied locally but have not completed the final regression run.
- Windows frozen build, release, installation and end-to-end testing against personal IPTV providers remain outstanding.
- Model license is CC BY-NC 4.0; weights are not included in the repository or release.
- Remote Desktop Commander timed out during final model-settings integration. Recover and inspect the actual Windows worktree before attempting a merge or release.
