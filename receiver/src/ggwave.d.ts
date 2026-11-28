declare module "ggwave" {
  export interface GgwaveModule {
    getDefaultParameters: () => {
      sampleRateInp: number;
      sampleRateOut: number;
      sampleRate: number;
      samplesPerFrame: number;
      soundMarkerThreshold: number;
      sampleFormatInp: unknown;
      sampleFormatOut: unknown;
      operatingMode: number;
    };
    ProtocolId: {
      GGWAVE_PROTOCOL_AUDIBLE_NORMAL: unknown;
      GGWAVE_PROTOCOL_AUDIBLE_FAST: unknown;
      GGWAVE_PROTOCOL_AUDIBLE_FASTEST: unknown;
      GGWAVE_PROTOCOL_ULTRASOUND_NORMAL: unknown;
      GGWAVE_PROTOCOL_ULTRASOUND_FAST: unknown;
      GGWAVE_PROTOCOL_ULTRASOUND_FASTEST: unknown;
    };
    SampleFormat: {
      GGWAVE_SAMPLE_FORMAT_F32: unknown;
      GGWAVE_SAMPLE_FORMAT_I16: unknown;
    };
    init: (params: Record<string, unknown>) => number;
    free: (instance: number) => void;
    encode: (
      instance: number,
      payload: string | Uint8Array | Int8Array,
      protocolId: unknown,
      volume: number
    ) => Int8Array;
    decode: (instance: number, waveform: Int8Array) => Uint8Array;
  }

  export default function ggwaveFactory(): Promise<GgwaveModule>;
}
