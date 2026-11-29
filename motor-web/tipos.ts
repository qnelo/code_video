export type ModoEscena = "canvas" | "svg" | "three";
export type FormatoVideo = "mp4" | "webm";

export interface ConfigProyecto {
  modo?: ModoEscena;
  fps?: number;
  segundos?: number;
  ancho?: number;
  alto?: number;
  formato?: FormatoVideo;
  crf?: number;
  fondo?: string;
  /** Ruta relativa a la carpeta del proyecto para mezclar audio al compilar el video. */
  audio?: string;
}

export interface ConfigNormalizada {
  modo: ModoEscena;
  fps: number;
  segundos: number;
  ancho: number;
  alto: number;
  formato: FormatoVideo;
  crf: number;
  fondo: string;
  audio?: string;
}

export const CONFIG_DEFECTO: ConfigNormalizada = {
  modo: "canvas",
  fps: 30,
  segundos: 4,
  ancho: 1920,
  alto: 1080,
  formato: "mp4",
  crf: 18,
  fondo: "#0b0f19",
};

export function normalizarConfig(raw?: ConfigProyecto): ConfigNormalizada {
  return {
    modo: raw?.modo ?? CONFIG_DEFECTO.modo,
    fps: raw?.fps ?? CONFIG_DEFECTO.fps,
    segundos: raw?.segundos ?? CONFIG_DEFECTO.segundos,
    ancho: raw?.ancho ?? CONFIG_DEFECTO.ancho,
    alto: raw?.alto ?? CONFIG_DEFECTO.alto,
    formato: raw?.formato ?? CONFIG_DEFECTO.formato,
    crf: raw?.crf ?? CONFIG_DEFECTO.crf,
    fondo: raw?.fondo ?? CONFIG_DEFECTO.fondo,
    audio: raw?.audio,
  };
}
