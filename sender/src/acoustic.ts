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
  const gg = await getGgwave();
  const audioCtx = new AudioContext({ sampleRate: 48000 });
  const params = gg.getDefaultParameters();
  params.sampleRateInp = audioCtx.sampleRate;
  params.sampleRateOut = audioCtx.sampleRate;
  const instance = gg.init(params);

  try {
    const waveform = gg.encode(
      instance,
      packetText,
      gg.ProtocolId.GGWAVE_PROTOCOL_AUDIBLE_FASTEST,
      15
    );
    const floats = new Float32Array(
      waveform.buffer,
      waveform.byteOffset,
      waveform.byteLength / 4
    );

    const buffer = audioCtx.createBuffer(1, floats.length, audioCtx.sampleRate);
    buffer.getChannelData(0).set(floats);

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
  } finally {
    gg.free(instance);
  }
}
