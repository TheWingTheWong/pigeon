import ggwaveFactory from "ggwave";
import { PACKET_BYTE_LENGTH, encodePacketText, extractPacketTextFromInput } from "@pigeon/codec";

interface GgwaveInstance {
  getDefaultParameters: () => Record<string, unknown>;
  init: (params: Record<string, unknown>) => number;
  free: (instance: number) => void;
  decode: (instance: number, waveform: Int8Array) => Uint8Array;
}

let cachedGgwave: Promise<GgwaveInstance> | null = null;

async function getGgwave(): Promise<GgwaveInstance> {
  if (!cachedGgwave) {
    cachedGgwave = (ggwaveFactory as unknown as () => Promise<GgwaveInstance>)();
  }
  return cachedGgwave;
}

function float32ToInt8Bytes(samples: Float32Array): Int8Array {
  return new Int8Array(samples.buffer, samples.byteOffset, samples.byteLength);
}

export interface AcousticListenerHandle {
  stop: () => void;
}

/**
 * Starts listening for a Pigeon acoustic chirp via ggwave.
 * Explicitly disables echoCancellation, noiseSuppression, and autoGainControl per SPEC.md §3.4.
 */
export async function startAcousticListener(
  onPacketText: (text: string) => void,
  onError: (message: string) => void
): Promise<AcousticListenerHandle> {
  const ggwave = await getGgwave();

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      echoCancellation: false,
      noiseSuppression: false,
      autoGainControl: false,
    },
    video: false,
  });

  const audioCtx = new AudioContext({ sampleRate: 48000 });
  const params = ggwave.getDefaultParameters();
  params.sampleRateInp = audioCtx.sampleRate;
  params.sampleRateOut = audioCtx.sampleRate;
  const instance = ggwave.init(params);

  const source = audioCtx.createMediaStreamSource(stream);
  const processor = audioCtx.createScriptProcessor(4096, 1, 1);

  let stopped = false;

  processor.onaudioprocess = (event) => {
    if (stopped) return;
    try {
      const input = event.inputBuffer.getChannelData(0);
      const copy = new Float32Array(input);
      const raw = ggwave.decode(instance, float32ToInt8Bytes(copy));
      if (raw && raw.length > 0) {
        const u8 = new Uint8Array(raw.buffer, raw.byteOffset, raw.byteLength);
        if (u8.length === PACKET_BYTE_LENGTH) {
          onPacketText(encodePacketText(u8));
        } else {
          const decodedText = new TextDecoder().decode(u8);
          if (decodedText.toUpperCase().includes("PGN1:")) {
            onPacketText(extractPacketTextFromInput(decodedText));
          }
        }
      }
    } catch (err) {
      onError(err instanceof Error ? err.message : "Acoustic decode error");
    }
  };

  source.connect(processor);
  processor.connect(audioCtx.destination);

  return {
    stop: () => {
      if (stopped) return;
      stopped = true;
      try {
        processor.disconnect();
        source.disconnect();
        stream.getTracks().forEach((t) => t.stop());
        ggwave.free(instance);
        void audioCtx.close();
      } catch {
        // ignore cleanup errors
      }
    },
  };
}
