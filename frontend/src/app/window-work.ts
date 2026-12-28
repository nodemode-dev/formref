import { api, request } from '../lib/api';
import { gpu } from '../lib/android';
import { t } from '../lib/i18n';
import type { Item, State } from '../lib/types';
import { keyHeaders } from '../lib/window-key';

/**
 * Work the engine does itself on a computer, done in the window on Android, where pdfium, ONNX Runtime and resvg have
 * no build: PDF pages and text with pdf.js, the U2Net and IS-Net background models with ONNX Runtime Web (WebGPU when
 * the device has it, WebAssembly otherwise), and SVG pictures drawn with resvg's WebAssembly build so exports, palettes
 * and sampling can use them. Each library loads the first time it is needed and never on a computer. The engine takes
 * the results through /api/android (backend/app/routers/android_window.py) and stores them as it stores its own.
 */

// The three libraries are not in the window's bundle: setup/build_android copies their release files, unmodified and
// with their worker, WebAssembly, fonts and decoders, beside the window in the APK only, so the desktop app is unchanged.
const WINDOW = '/window/';
const library = <T>(path: string): Promise<T> => import(/* @vite-ignore */ `${WINDOW}${path}`) as Promise<T>;

async function bytes(asset: string): Promise<ArrayBuffer> {
  const response = await fetch(api.assetUrl(asset), { headers: keyHeaders() });
  if (!response.ok) throw new Error(t('Registered asset bytes are missing.'));
  return response.arrayBuffer();
}

function png(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((done, fail) => canvas.toBlob(blob => blob ? done(blob) : fail(new Error(t('Registered image cannot be decoded.'))), 'image/png'));
}

function canvas(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const out = document.createElement('canvas');
  out.width = width;
  out.height = height;
  const context = out.getContext('2d', { willReadFrequently: true });
  if (!context) throw new Error(t('Registered image cannot be decoded.'));
  return [out, context];
}

/* PDF pages and PDF text (pdf.js) */

type PdfLib = typeof import('pdfjs-dist');
let pdfLib: Promise<PdfLib> | null = null;

/** pdf.js needs Promise.withResolvers, which came with Chrome 119. An older WebView gets it here and reads the PDF without a worker, since a worker would lack it too. */
async function loadPdfLib(): Promise<PdfLib> {
  const promises = Promise as unknown as { withResolvers?: () => object };
  if (!promises.withResolvers) {
    promises.withResolvers = () => {
      let resolve, reject;
      const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
      return { promise, resolve, reject };
    };
    (globalThis as { pdfjsWorker?: unknown }).pdfjsWorker = await library('pdfjs/pdf.worker.min.mjs');
  }
  const loaded = await library<PdfLib>('pdfjs/pdf.min.mjs');
  loaded.GlobalWorkerOptions.workerSrc = `${WINDOW}pdfjs/pdf.worker.min.mjs`;
  return loaded;
}

async function openPdf(asset: string) {
  const lib = await (pdfLib ??= loadPdfLib());
  try {
    return await lib.getDocument({
      data: new Uint8Array(await bytes(asset)), enableXfa: false,
      cMapUrl: `${WINDOW}pdfjs/cmaps/`, cMapPacked: true, standardFontDataUrl: `${WINDOW}pdfjs/standard_fonts/`, wasmUrl: `${WINDOW}pdfjs/wasm/`,
    }).promise;
  } catch {
    throw new Error(t('The PDF cannot be opened (damaged or password protected).'));
  }
}

/** PDF Pages to Images on Android: the pages drawn by pdf.js at `dpi` (capped at the 64 megapixel limit, as the engine caps them), laid out by the engine. */
export async function windowPdfPages(board: string, item: Item, first: number, last: number, dpi: number): Promise<State & { added: string[]; pages: number }> {
  if (!(dpi >= 36 && dpi <= 600)) throw new Error(t('Resolution is from 36 to 600 dpi.'));
  const document = await openPdf(item.asset_id!);
  try {
    const total = document.numPages;
    const end = last <= 0 ? total : Math.min(last, total);
    const start = Math.max(1, first);
    if (start > end) throw new Error(t('The PDF has {0} pages.', { 0: total }));
    if (end - start + 1 > 200) throw new Error(t('Choose at most {0} pages at a time.', { 0: 200 }));
    const form = new FormData();
    form.append('total', String(total));
    for (let number = start; number <= end; number++) {
      const page = await document.getPage(number);
      const size = page.getViewport({ scale: 1 });
      let scale = dpi / 72;
      const pixels = size.width * scale * size.height * scale;
      if (pixels > 64_000_000) scale *= Math.sqrt(64_000_000 / pixels);
      const view = page.getViewport({ scale });
      const [out, context] = canvas(Math.ceil(view.width), Math.ceil(view.height));
      context.fillStyle = '#ffffff';
      context.fillRect(0, 0, out.width, out.height);
      await page.render({ canvas: out, canvasContext: context, viewport: view }).promise;
      form.append('numbers', String(number));
      form.append('widths', String(size.width));
      form.append('heights', String(size.height));
      form.append('files', await png(out), `p${number}.png`);
      out.width = out.height = 0;
      page.cleanup();
    }
    return await request(`/android/boards/${board}/items/${item.id}/pdf-pages`, { method: 'POST', body: form });
  } finally {
    void document.loadingTask.destroy();
  }
}

/** The text of each page, whitespace collapsed, for board search (the engine's limits: 2000 pages, 2 million characters). */
export async function windowPdfText(asset: string): Promise<string[]> {
  const document = await openPdf(asset);
  try {
    const pages: string[] = [];
    let used = 0;
    for (let number = 1; number <= Math.min(document.numPages, 2000); number++) {
      const page = await document.getPage(number);
      const content = await page.getTextContent();
      const text = content.items.map(entry => ('str' in entry ? entry.str + (entry.hasEOL ? '\n' : '') : '')).join('').slice(0, Math.max(0, 2_000_000 - used));
      used += text.length;
      pages.push(text.split(/\s+/).filter(Boolean).join(' '));
      page.cleanup();
    }
    return pages;
  } finally {
    void document.loadingTask.destroy();
  }
}

/* SVG pictures (resvg) */

type Resvg = typeof import('@resvg/resvg-wasm');
let resvgLib: Promise<Resvg> | null = null;
const drawn = new Map<string, Promise<Blob>>();

/** An SVG asset drawn at the size the engine gives it, kept by the engine for exports, palettes and sampling. */
function drawSvg(asset: string): Promise<Blob> {
  let pending = drawn.get(asset);
  if (!pending) {
    pending = (async () => {
      const lib = await (resvgLib ??= library<Resvg>('resvg/index.mjs').then(async loaded => { await loaded.initWasm(fetch(`${WINDOW}resvg/index_bg.wasm`)); return loaded; }));
      const size = await request<{ width: number; height: number; ready: boolean }>(`/android/assets/${asset}/raster`);
      const svg = new TextDecoder().decode(await bytes(asset));
      const image = new lib.Resvg(svg, { fitTo: { mode: 'width', value: size.width } }).render();
      const blob = new Blob([image.asPng().slice()], { type: 'image/png' });
      image.free();
      if (!size.ready) await request(`/android/assets/${asset}/raster`, { method: 'PUT', body: blob, headers: { 'Content-Type': 'image/png' } });
      return blob;
    })();
    pending.catch(() => drawn.delete(asset));
    drawn.set(asset, pending);
  }
  return pending;
}

let svgWork: Promise<unknown> = Promise.resolve();

/** Draws the board's SVG pictures the engine has no drawing of yet; exports wait for it (lib/android.ts). */
export function drawBoardSvgs(state: State): void {
  const assets = new Set(state.board.items.filter(item => item.kind === 'image' && item.asset_id && item.data.mime === 'image/svg+xml').map(item => item.asset_id!));
  const fresh = [...assets].filter(asset => !drawn.has(asset));
  if (fresh.length) svgWork = Promise.all([svgWork, ...fresh.map(asset => drawSvg(asset).catch(() => undefined))]);
}

export const svgsDrawn = (): Promise<unknown> => svgWork;

/* Background models (ONNX Runtime Web) */

type Ort = typeof import('onnxruntime-web');
let ortLib: Promise<Ort> | null = null;
const sessions = new Map<string, Promise<import('onnxruntime-web').InferenceSession>>();
const FILES: Record<string, string> = { 'object-cutout': 'u2netp.onnx', 'person-cutout': 'u2net_human_seg.onnx', 'sharp-cutout': 'isnet-general-use.onnx' };
const MEAN = [0.485, 0.456, 0.406], STD = [0.229, 0.224, 0.225];

function session(file: string) {
  let pending = sessions.get(file);
  if (!pending) {
    pending = (async () => {
      const ort = await (ortLib ??= library<Ort>('ort/ort.bundle.min.mjs').then(loaded => {
        // Only the WebAssembly file is fetched; its JavaScript glue is inside ort.bundle.min.mjs.
        loaded.env.wasm.wasmPaths = { wasm: `${WINDOW}ort/ort-wasm-simd-threaded.jsep.wasm` };
        loaded.env.wasm.numThreads = 1;
        loaded.env.wasm.proxy = false;
        return loaded;
      }));
      const response = await fetch(`/api/android/models/${file}`, { headers: keyHeaders() });
      if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || t('Background removal could not start in this window.'));
      const model = new Uint8Array(await response.arrayBuffer());
      const providers = gpu() === 'webgpu' ? ['webgpu', 'wasm'] : ['wasm'];
      try {
        return await ort.InferenceSession.create(model, { executionProviders: providers, graphOptimizationLevel: 'all' });
      } catch {
        throw new Error(t('Background removal could not start in this window.'));
      }
    })();
    pending.catch(() => sessions.delete(file));
    sessions.set(file, pending);
  }
  return pending;
}

/** The image as the model sees it: `size` square, channels first, as FormCut normalises it for U2Net or IS-Net. */
function input(source: ImageBitmap, size: number, isnet: boolean): Float32Array {
  const [, context] = canvas(size, size);
  context.imageSmoothingQuality = 'high';
  context.drawImage(source, 0, 0, size, size);
  const pixels = context.getImageData(0, 0, size, size).data;
  const plane = size * size;
  const out = new Float32Array(3 * plane);
  let top = 1;
  if (isnet) for (let i = 0; i < plane; i++) top = Math.max(top, pixels[i * 4], pixels[i * 4 + 1], pixels[i * 4 + 2]);
  for (let i = 0; i < plane; i++) {
    for (let c = 0; c < 3; c++) out[c * plane + i] = isnet ? pixels[i * 4 + c] / top - 0.5 : (pixels[i * 4 + c] / 255 - MEAN[c]) / STD[c];
  }
  return out;
}

function stretch(values: Float32Array): Float32Array {
  let low = Infinity, high = -Infinity;
  for (const v of values) { low = Math.min(low, v); high = Math.max(high, v); }
  const range = Math.max(1e-6, high - low);
  return values.map(v => (v - low) / range);
}

async function run(method: string, source: ImageBitmap): Promise<{ matte: Float32Array; size: number }> {
  const isnet = method === 'sharp-cutout';
  const size = isnet ? 1024 : 320;
  const ort = await ortLib!;
  const model = await session(FILES[method]);
  const feeds = { [model.inputNames[0]]: new ort.Tensor('float32', input(source, size, isnet), [1, 3, size, size]) };
  const results = await model.run(feeds);
  const output = results[model.outputNames[0]];
  const matte = stretch((output.data as Float32Array).slice(0, size * size));
  for (const value of Object.values(results)) value.dispose();
  return { matte, size };
}

async function matte(method: string, source: ImageBitmap) {
  await session(FILES[method === 'auto' ? 'person-cutout' : method]);
  if (method !== 'auto') return run(method, source);
  // FormCut's BG4: the person model's matte stands when it holds at least one percent of the frame; else the object model answers.
  const person = await run('person-cutout', source);
  const kept = person.matte.reduce((sum, v) => sum + (v > 0.5 ? 1 : 0), 0) / person.matte.length;
  if (kept >= 0.01) return person;
  await session(FILES['object-cutout']);
  return run('object-cutout', source);
}

async function picture(item: Item): Promise<ImageBitmap> {
  const cutout = item.data.cutout as { original?: string } | null | undefined;
  const asset = cutout?.original || item.asset_id!;
  const data = await bytes(asset);
  // The engine stores an SVG as text that starts with <svg or an XML declaration (core/store.py import_asset).
  const head = new TextDecoder().decode(data.slice(0, 4096)).trimStart();
  const blob = head.startsWith('<svg') || (head.startsWith('<?xml') && head.includes('<svg')) ? await drawSvg(asset) : new Blob([data]);
  try {
    return await createImageBitmap(blob, { imageOrientation: 'from-image', premultiplyAlpha: 'none' });
  } catch {
    throw new Error(t('Registered image cannot be decoded.'));
  }
}

/** The cutout of one image: the matte at the image's size, shaped as FormCut shapes it, times the image's own alpha. */
async function cut(method: string, item: Item): Promise<Blob> {
  const source = await picture(item);
  try {
    const { matte: values, size } = await matte(method, source);
    const [small, smallContext] = canvas(size, size);
    const grey = smallContext.createImageData(size, size);
    values.forEach((v, i) => { const level = Math.round(v * 255); grey.data.set([level, level, level, 255], i * 4); });
    smallContext.putImageData(grey, 0, 0);
    const [out, context] = canvas(source.width, source.height);
    context.imageSmoothingQuality = 'high';
    context.drawImage(small, 0, 0, source.width, source.height);
    const scaled = context.getImageData(0, 0, source.width, source.height).data;
    context.clearRect(0, 0, out.width, out.height);
    context.drawImage(source, 0, 0);
    const image = context.getImageData(0, 0, source.width, source.height);
    let kept = 0;
    const count = source.width * source.height;
    for (let i = 0; i < count; i++) {
      const shaped = Math.min(1, Math.max(0, (scaled[i * 4] / 255 - 0.5 + 0.05) / 0.1));
      if (shaped > 0.5) kept++;
      image.data[i * 4 + 3] = Math.round(Math.round(shaped * 255) * image.data[i * 4 + 3] / 255);
    }
    if (kept / count < 0.002) throw new Error(`${t('The model found nothing to keep in this image. Try another model')}.`);
    if (kept / count > 0.995) throw new Error(t('The model kept the whole image, so there was no background to remove.'));
    context.putImageData(image, 0, 0);
    const blob = await png(out);
    out.width = out.height = small.width = small.height = 0;
    return blob;
  } finally {
    source.close();
  }
}

/** Remove Background on Android with a model: each image cut in the window, then stored by the engine as one undoable step. */
export async function windowCutouts(board: string, method: string, images: Item[]): Promise<State & { skipped?: { id: string; reason: string }[] }> {
  const form = new FormData();
  form.append('method', method);
  const skipped: { id: string; reason: string }[] = [];
  for (const item of images) {
    // As on the engine, one unsuitable image in a selection is reported back instead of stopping the rest.
    const made = await cut(method, item).catch((reason: unknown) => {
      if (images.length === 1) throw reason;
      skipped.push({ id: item.id, reason: reason instanceof Error ? reason.message : String(reason) });
      return null;
    });
    if (made) { form.append('ids', item.id); form.append('files', made, `${item.id}.png`); }
  }
  if (!form.getAll('ids').length) throw new Error(skipped[0]?.reason || t('Background removal could not start in this window.'));
  const next = await request<State & { skipped?: { id: string; reason: string }[] }>(`/android/boards/${board}/background`, { method: 'POST', body: form });
  return { ...next, skipped };
}
