# Reproduce the preliminary benchmark
From a writable sandbox with Node 22.12+ and ffmpeg with libflite:
    git clone https://github.com/sachinkesiraju/jax-realtime.git upstream
    git -C upstream checkout af0eef55bfecfe941912f1cc2831fb99597ce3ac
    (cd upstream && npm ci --ignore-scripts && npm run typecheck && npm run build && npm run test:asr && npm run probe:pcm && node --experimental-strip-types tests/sentence-split.test.ts)
    mkdir -p fixtures
    ffmpeg -hide_banner -loglevel error -f lavfi -i "flite=text='What is the current state of the alliance? Tell me about the corridor.':voice=slt" -ar 16000 -ac 1 -f f32le fixtures/speech.f32
    ffmpeg -hide_banner -loglevel error -f lavfi -i "flite=text='Could you explain the meaning of the quiet war?':voice=rms" -ar 16000 -ac 1 -f f32le fixtures/speech2.f32
    node --experimental-strip-types vad-bench.mjs
Place vad-bench.mjs next to upstream/ and fixtures/. Check the VAD weight SHA against recorded JSON. Fixture generation is synthetic, non-personal; timings vary by hardware. No GitHub runners required.
