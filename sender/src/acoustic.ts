import ggwaveFactory, { type GgwaveModule } from "ggwave";

let cachedGgwave: Promise<GgwaveModule> | null = null;

async function getGgwave(): Promise<GgwaveModule> {
  if (!cachedGgwave) {
    cachedGgwave = ggwaveFactory();
  }
  return cachedGgwave;
}

/**
 * Generates and plays a ~3.0-second audible ggwave chirp carrying the raw 23-byte
 * binary packet (or fallback string) using GGWAVE_PROTOCOL_AUDIBLE_NORMAL for maximum
 * over-the-air reliability across laptop speakers and iOS/Android 44.1/48 kHz mics.
 */
export async function playPacketChirp(payload: Uint8Array | string): Promise<number> {
  // Create AudioContext synchronously during user gesture so Safari/Chrome allow playback
  const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  const audioCtx = new AudioCtx({ sampleRate: 48000 });
  if (audioCtx.state === "suspended") {
    await audioCtx.resume();
  }

  const gg = await getGgwave();
  const params = gg.getDefaultParameters();
  params.sampleRateInp = audioCtx.sampleRate;
  params.sampleRateOut = audioCtx.sampleRate;
  const instance = gg.init(params);

  try {
    const encodedInput =
      typeof payload === "string"
        ? payload
        : new Int8Array(payload.buffer.slice(payload.byteOffset, payload.byteOffset + payload.byteLength));
    const waveform = gg.encode(
      instance,
      encodedInput,
      gg.ProtocolId.GGWAVE_PROTOCOL_AUDIBLE_NORMAL,
      65
    );
    // Copy out of WASM heap so byteOffset is guaranteed 4-byte aligned and survives gg.free()
    const alignedBuf = waveform.buffer.slice(
      waveform.byteOffset,
      waveform.byteOffset + waveform.byteLength
    );
    const floats = new Float32Array(alignedBuf);

    const buffer = audioCtx.createBuffer(1, floats.length, audioCtx.sampleRate);
    buffer.getChannelData(0).set(floats);

    if (audioCtx.state === "suspended") {
      await audioCtx.resume();
    }

    const source = audioCtx.createBufferSource();
    source.buffer = buffer;
    source.connect(audioCtx.destination);
    source.start();

    const durationMs = Math.round((floats.length / audioCtx.sampleRate) * 1000);
    await new Promise<void>((resolve) => {
      source.onended = () => {
        void audioCtx.close();
        resolve();
      };
    });
    return durationMs;
  } catch (err) {
    void audioCtx.close();
    throw err;
  } finally {
    gg.free(instance);
  }
}
