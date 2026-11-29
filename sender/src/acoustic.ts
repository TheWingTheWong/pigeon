import ggwaveFactory, { type GgwaveModule } from "ggwave";

let cachedGgwave: Promise<GgwaveModule> | null = null;

async function getGgwave(): Promise<GgwaveModule> {
  if (!cachedGgwave) {
    cachedGgwave = ggwaveFactory();
  }
  return cachedGgwave;
}

/**
 * Generates and plays a real ~2.03-second audible ggwave chirp carrying the
 * 42-char PGN1:... packet text (GGWAVE_PROTOCOL_AUDIBLE_FASTEST).
 */
export async function playPacketChirp(packetText: string): Promise<number> {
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
    const waveform = gg.encode(
      instance,
      packetText,
      gg.ProtocolId.GGWAVE_PROTOCOL_AUDIBLE_FASTEST,
      45
    );
    const floats = new Float32Array(
      waveform.buffer,
      waveform.byteOffset,
      waveform.byteLength / 4
    );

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
