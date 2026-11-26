import { useEffect, useState } from "react";

/**
 * Preview source (data URL) for a File/Blob. Uses FileReader callbacks so no
 * state is set synchronously inside the effect and nothing needs revoking,
 * which keeps it correct under React StrictMode double-invocation.
 */
export function useObjectUrl(file) {
  const [state, setState] = useState({ file: null, src: null });

  useEffect(() => {
    if (!file) return undefined;
    let cancelled = false;
    const reader = new FileReader();
    reader.onload = () => {
      if (!cancelled) setState({ file, src: reader.result });
    };
    reader.readAsDataURL(file);
    return () => {
      cancelled = true;
    };
  }, [file]);

  return state.file === file ? state.src : null;
}

const readAll = (files) =>
  Promise.all(
    files.map(
      (file) =>
        new Promise((resolve) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result);
          reader.onerror = () => resolve(null);
          reader.readAsDataURL(file);
        }),
    ),
  );

/** Same as useObjectUrl for an array of files (order preserved). */
export function useObjectUrls(files) {
  const [state, setState] = useState({ files: null, srcs: [] });

  useEffect(() => {
    if (!files || files.length === 0) return undefined;
    let cancelled = false;
    readAll(files).then((srcs) => {
      if (!cancelled) setState({ files, srcs });
    });
    return () => {
      cancelled = true;
    };
  }, [files]);

  return state.files === files ? state.srcs : [];
}
