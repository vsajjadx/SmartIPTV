# SmartIPTV 1.6.0 — verified release

## Features
- Manual HLS rendition selection and Auto mode in both playback docks. The selected master preserves referenced audio groups. Switching variant restarts the live capture session, so old retained media is not carried across incompatible renditions.
- Live captions are indexed to the media clock, with contiguous decoded PCM including silence, recognized utterance timestamps, an ordered translation frontier and a shared local timeshift reader. The synchronized mode intentionally buffers playback to give recognition/translation time. If the processor fails or cannot keep up, it reports failure and resumes rather than pretending untranslated text is a translation.
- Editable target-language list with 44 choices, including English and Persian. Auto translation uses local engines only; online translation is available only when explicitly selected. The optional NLLB-200 distilled 600M INT8 model is separate from application files, with resumable installation and validation. Model license: CC BY-NC 4.0 (noncommercial). See the pinned model repository and upstream attribution in tv_mt_model.py.

## Validation
- Local Windows: 121 tests and 28 subtests passed, exit 0.
- GitHub PR #6: Windows and Ubuntu test jobs passed.
- Native local HTTP HLS fixture: 180p selected -> 320x180; 360p selected -> 640x360; two audio tracks reported, fresh timeshift buffer of 2 seconds, original channel identity preserved. Exit 0.
- Native live English speech translated to Persian with CUDA Whisper large-v3-turbo and CUDA NLLB. The two complete post-priming utterances started at 8 and 14 seconds; captions became visible at 8.145 and 13.985 seconds. Playback was about five seconds behind the newest retained media. The initial cue was shown mid-utterance during startup. The generated translations were replayed after seek; pause and rewind passed. One upstream stream connection. Exit 0. The isolated test profile cleanup emitted a locked NVIDIA ComputeCache file warning.
- All 43 non-English language targets exposed by the UI produced nonempty translated text in a single English sentence inference test; English is also available. This is inference coverage, not a linguistic accuracy guarantee for every language pair.
- The full entry and all modified packaged modules matched the final source bytecode. Staged Windows executable startup and Qt event-loop shutdown passed with exit 0, no new crash reports. The installed executable SHA-256 matched the tested build after replacement, and the installed process responded.
- Live tests use generated audio/video and an isolated profile. No personal playlist or subscription source is included. Real-world caption accuracy, latency and available HLS variants depend on the stream, decoder and recognition model. Frame-exact synchronization is not guaranteed. The update ZIP is incremental and requires the exact supported 1.5.1 base; it is not a standalone distribution.

![Quality selector](images/v160-quality-dock.png)
![Compact quality selector](images/v160-quality-mini.png)
![Persian live caption controls](images/v160-caption-dock-fa.png)
