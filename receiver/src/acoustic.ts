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
  onError: (message: string) => void,
  onLevel?: (level0to100: number) => void
): Promise<AcousticListenerHandle> {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    throw new Error("Microphone is unavailable in this browser. Open via HTTPS or use Scan QR.");
  }

  // Create AudioContext synchronously during the tap gesture (required by iOS Safari & Chrome)
  const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  const audioCtx = new AudioCtx({ sampleRate: 48000 });

  let stream: MediaStream;
  let ggwave: GgwaveInstance;
  try {
    if (audioCtx.state === "suspended") {
      await audioCtx.resume();
    }
    [ggwave, stream] = await Promise.all([
      getGgwave(),
      navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: false,
          noiseSuppression: false,
          autoGainControl: false,
        },
        video: false,
      }),
    ]);
  } catch (err) {
    void audioCtx.close();
    const name = err instanceof Error ? err.name : "";
    if (name === "NotAllowedError" || name === "PermissionDeniedError") {
      throw new Error("Microphone permission was denied. Allow mic access in browser settings and tap Listen (Mic) again.");
    }
    if (name === "NotFoundError") {
      throw new Error("No microphone found on this device. Use Scan QR or Paste Code instead.");
    }
    throw new Error(err instanceof Error ? err.message : "Could not start microphone listener.");
  }

  if (audioCtx.state === "suspended") {
    await audioCtx.resume();
  }

  const params = ggwave.getDefaultParameters();
  params.sampleRateInp = audioCtx.sampleRate;
  params.sampleRateOut = audioCtx.sampleRate;
  const instance = ggwave.init(params);

  const source = audioCtx.createMediaStreamSource(stream);
  const processor = audioCtx.createScriptProcessor(4096, 1, 1);
  // Zero-gain sink keeps ScriptProcessor ticking on iOS/Chrome with zero speaker feedback
  const silentGain = audioCtx.createGain();
  silentGain.gain.value = 0;

  let stopped = false;

  processor.onaudioprocess = (event) => {
    if (stopped) return;
    try {
      const input = event.inputBuffer.getChannelData(0);
      if (onLevel) {
        let sumSq = 0;
        for (let i = 0; i < input.length; i += 8) {
          sumSq += input[i]! * input[i]!;
        }
        const rms = Math.sqrt(sumSq / (input.length / 8));
        onLevel(Math.min(100, Math.round(rms * 400)));
      }
      const copy = new Float32Array(input);
      const raw = ggwave.decode(instance, float32ToInt8Bytes(copy));
      if (raw && raw.length > 0) {
        const u8 = new Uint8Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength));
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
  processor.connect(silentGain);
  silentGain.connect(audioCtx.destination);

  return {
    stop: () => {
      if (stopped) return;
      stopped = true;
      try {
        processor.disconnect();
        silentGain.disconnect();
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
