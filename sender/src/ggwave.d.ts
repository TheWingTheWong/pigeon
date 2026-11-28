declare module "ggwave" {
  export interface GgwaveModule {
    getDefaultParameters: () => Record<string, unknown>;
    ProtocolId: {
      GGWAVE_PROTOCOL_AUDIBLE_NORMAL: unknown;
      GGWAVE_PROTOCOL_AUDIBLE_FAST: unknown;
      GGWAVE_PROTOCOL_AUDIBLE_FASTEST: unknown;
    };
    init: (params: Record<string, unknown>) => number;
    free: (instance: number) => void;
    encode: (
      instance: number,
      payload: string | Uint8Array | Int8Array,
      protocolId: unknown,
      volume: number
    ) => Int8Array;
    decode: (instance: number, waveform: Int8Array) => Int8Array;
  }

  export default function ggwaveFactory(): Promise<GgwaveModule>;
}
