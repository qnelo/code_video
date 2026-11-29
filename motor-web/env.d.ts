declare module "@proyecto" {
  export const CONFIG: import("./tipos").ConfigProyecto | undefined;
  export function setup(...args: unknown[]): unknown;
  export function draw(...args: unknown[]): unknown;
}
