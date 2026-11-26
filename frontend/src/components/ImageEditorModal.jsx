import { useState, useEffect, useRef } from "react";
import { removeBgApi } from "../api.js";

export default function ImageEditorModal({ isOpen, onClose, imageFile, onSave }) {
  const [originalImage, setOriginalImage] = useState(null);
  const [workingCanvas, setWorkingCanvas] = useState(null);
  const [activeTab, setActiveTab] = useState("visual"); // "visual" | "code"
  const [codeText, setCodeText] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [loading, setLoading] = useState(false);

  // Visual parameters
  const [cropCoords, setCropCoords] = useState({ x_start: 0, y_start: 0, x_end: 0, y_end: 0 });
  const [resizeMode, setResizeMode] = useState("exact"); // "exact" | "scale"
  const [resizeWidth, setResizeWidth] = useState(300);
  const [resizeHeight, setResizeHeight] = useState(300);
  const [resizeScaleX, setResizeScaleX] = useState(0.5);
  const [resizeScaleY, setResizeScaleY] = useState(0.5);
  const [simpleBgColor, setSimpleBgColor] = useState("#ffffff");
  const [simpleBgTolerance, setSimpleBgTolerance] = useState(30);

  const displayCanvasRef = useRef(null);

  // Load image on open
  useEffect(() => {
    if (isOpen && imageFile) {
      setStatusMsg("Loading image...");
      const img = new Image();
      img.onload = () => {
        setOriginalImage(img);
        // Create initial working canvas
        const canvas = document.createElement("canvas");
        canvas.width = img.naturalWidth;
        canvas.height = img.naturalHeight;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(img, 0, 0);
        setWorkingCanvas(canvas);

        // Reset inputs
        setCropCoords({ x_start: 0, y_start: 0, x_end: img.naturalWidth, y_end: img.naturalHeight });
        setResizeWidth(img.naturalWidth);
        setResizeHeight(img.naturalHeight);
        setResizeScaleX(0.5);
        setResizeScaleY(0.5);

        // Populate initial python script
        setCodeText(
          `import cv2\n\n# Load original image\nimg = cv2.imread('image.jpg')\n\n# Apply transformations here:\n`
        );
        setStatusMsg("Image loaded successfully");
      };
      img.onerror = () => {
        setStatusMsg("Error loading image file");
      };
      img.src = URL.createObjectURL(imageFile);
    } else {
      setOriginalImage(null);
      setWorkingCanvas(null);
    }
  }, [isOpen, imageFile]);

  // Redraw canvas with crop guides if visual parameters are adjusted
  useEffect(() => {
    if (!workingCanvas || !displayCanvasRef.current) return;
    const canvas = displayCanvasRef.current;
    canvas.width = workingCanvas.width;
    canvas.height = workingCanvas.height;
    const ctx = canvas.getContext("2d");

    // Clear and draw working canvas image
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(workingCanvas, 0, 0);

    // If cropCoords are modified from full bounds, draw crop overlay guide
    const { x_start, y_start, x_end, y_end } = cropCoords;
    const hasCropAdjustments =
      x_start > 0 || y_start > 0 || x_end < workingCanvas.width || y_end < workingCanvas.height;

    if (hasCropAdjustments) {
      // Semi-transparent overlay outside the crop zone
      ctx.fillStyle = "rgba(0, 0, 0, 0.45)";
      
      // Top section
      ctx.fillRect(0, 0, canvas.width, y_start);
      // Bottom section
      ctx.fillRect(0, y_end, canvas.width, canvas.height - y_end);
      // Left section
      ctx.fillRect(0, y_start, x_start, y_end - y_start);
      // Right section
      ctx.fillRect(x_end, y_start, canvas.width - x_end, y_end - y_start);

      // Dashed border around crop region
      ctx.strokeStyle = "#daa520";
      ctx.lineWidth = 2;
      ctx.setLineDash([6, 4]);
      ctx.strokeRect(x_start, y_start, x_end - x_start, y_end - y_start);
      ctx.setLineDash([]);
    }
  }, [workingCanvas, cropCoords]);

  if (!isOpen) return null;

  // Append new python commands and show console tab briefly or log
  const appendPythonCode = (command) => {
    setCodeText((prev) => {
      // Remove double blank lines
      const cleanPrev = prev.trimEnd();
      return `${cleanPrev}\n${command}\n`;
    });
  };

  // 1. FLIP
  const handleFlip = (val) => {
    if (!workingCanvas) return;
    setStatusMsg(`Applying cv2.flip(img, ${val})`);
    
    const tempCanvas = document.createElement("canvas");
    tempCanvas.width = workingCanvas.width;
    tempCanvas.height = workingCanvas.height;
    const tempCtx = tempCanvas.getContext("2d");

    if (val === 1) {
      // Horizontal
      tempCtx.translate(workingCanvas.width, 0);
      tempCtx.scale(-1, 1);
      appendPythonCode("img = cv2.flip(img, 1)  # Flip horizontally (Y-axis)");
    } else if (val === 0) {
      // Vertical
      tempCtx.translate(0, workingCanvas.height);
      tempCtx.scale(1, -1);
      appendPythonCode("img = cv2.flip(img, 0)  # Flip vertically (X-axis)");
    } else if (val === -1) {
      // Both
      tempCtx.translate(workingCanvas.width, workingCanvas.height);
      tempCtx.scale(-1, -1);
      appendPythonCode("img = cv2.flip(img, -1) # Flip horizontally & vertically");
    }

    tempCtx.drawImage(workingCanvas, 0, 0);
    setWorkingCanvas(tempCanvas);

    // Reset crop bounds to the new dimensions
    setCropCoords({ x_start: 0, y_start: 0, x_end: tempCanvas.width, y_end: tempCanvas.height });
  };

  // 2. ROTATE
  const handleRotate = (angle) => {
    if (!workingCanvas) return;
    setStatusMsg(`Rotating image by ${angle}°`);

    const tempCanvas = document.createElement("canvas");
    if (angle === 90 || angle === 270) {
      tempCanvas.width = workingCanvas.height;
      tempCanvas.height = workingCanvas.width;
    } else {
      tempCanvas.width = workingCanvas.width;
      tempCanvas.height = workingCanvas.height;
    }

    const tempCtx = tempCanvas.getContext("2d");
    if (angle === 90) {
      tempCtx.translate(workingCanvas.height, 0);
      tempCtx.rotate(Math.PI / 2);
      appendPythonCode("img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)");
    } else if (angle === 180) {
      tempCtx.translate(workingCanvas.width, workingCanvas.height);
      tempCtx.rotate(Math.PI);
      appendPythonCode("img = cv2.rotate(img, cv2.ROTATE_180)");
    } else if (angle === 270) {
      tempCtx.translate(0, workingCanvas.width);
      tempCtx.rotate(-Math.PI / 2);
      appendPythonCode("img = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)");
    }

    tempCtx.drawImage(workingCanvas, 0, 0);
    setWorkingCanvas(tempCanvas);
    setCropCoords({ x_start: 0, y_start: 0, x_end: tempCanvas.width, y_end: tempCanvas.height });
  };

  // 3. RESIZE
  const handleResize = () => {
    if (!workingCanvas) return;

    const tempCanvas = document.createElement("canvas");
    let w = workingCanvas.width;
    let h = workingCanvas.height;

    if (resizeMode === "exact") {
      w = parseInt(resizeWidth, 10);
      h = parseInt(resizeHeight, 10);
      if (isNaN(w) || isNaN(h) || w <= 0 || h <= 0) {
        alert("Enter valid width and height dimensions");
        return;
      }
      tempCanvas.width = w;
      tempCanvas.height = h;
      appendPythonCode(`img = cv2.resize(img, (${w}, ${h}), interpolation=cv2.INTER_LINEAR)`);
    } else {
      const fx = parseFloat(resizeScaleX);
      const fy = parseFloat(resizeScaleY);
      if (isNaN(fx) || isNaN(fy) || fx <= 0 || fy <= 0) {
        alert("Enter valid scale factors");
        return;
      }
      w = Math.round(workingCanvas.width * fx);
      h = Math.round(workingCanvas.height * fy);
      tempCanvas.width = w;
      tempCanvas.height = h;
      appendPythonCode(`img = cv2.resize(img, (0, 0), fx=${fx}, fy=${fy}, interpolation=cv2.INTER_LINEAR)`);
    }

    const tempCtx = tempCanvas.getContext("2d");
    tempCtx.drawImage(workingCanvas, 0, 0, w, h);
    setWorkingCanvas(tempCanvas);
    setCropCoords({ x_start: 0, y_start: 0, x_end: w, y_end: h });
    setStatusMsg(`Resized image to ${w} x ${h}`);
  };

  // 4. CROP
  const handleCrop = () => {
    if (!workingCanvas) return;
    const { x_start, y_start, x_end, y_end } = cropCoords;
    const w = x_end - x_start;
    const h = y_end - y_start;

    if (w <= 0 || h <= 0) {
      alert("Invalid crop selection area");
      return;
    }

    setStatusMsg(`Applying crop: img[${y_start}:${y_end}, ${x_start}:${x_end}]`);
    const tempCanvas = document.createElement("canvas");
    tempCanvas.width = w;
    tempCanvas.height = h;
    const tempCtx = tempCanvas.getContext("2d");
    tempCtx.drawImage(workingCanvas, x_start, y_start, w, h, 0, 0, w, h);

    setWorkingCanvas(tempCanvas);
    setCropCoords({ x_start: 0, y_start: 0, x_end: w, y_end: h });
    appendPythonCode(`img = img[${y_start}:${y_end}, ${x_start}:${x_end}]  # Crop sliced region`);
  };

  // 5. REMOVE BACKGROUND (AI)
  const handleAiRemoveBg = async () => {
    if (!workingCanvas) return;
    setLoading(true);
    setStatusMsg("Calling ML service `/remove-bg`...");

    try {
      const blob = await new Promise((resolve) => workingCanvas.toBlob(resolve, "image/png"));
      const file = new File([blob], "image.png", { type: "image/png" });

      const bgRemovedBlob = await removeBgApi(file);
      const img = new Image();
      img.onload = () => {
        const tempCanvas = document.createElement("canvas");
        tempCanvas.width = img.naturalWidth;
        tempCanvas.height = img.naturalHeight;
        const tempCtx = tempCanvas.getContext("2d");
        tempCtx.drawImage(img, 0, 0);

        setWorkingCanvas(tempCanvas);
        setCropCoords({ x_start: 0, y_start: 0, x_end: img.naturalWidth, y_end: img.naturalHeight });
        appendPythonCode("img = cv2.remove_bg(img)  # Remove background (rembg AI)");
        setLoading(false);
        setStatusMsg("Background removed using AI neural model");
      };
      img.onerror = () => {
        throw new Error("Failed to load processed transparent image");
      };
      img.src = URL.createObjectURL(bgRemovedBlob);
    } catch (e) {
      console.error(e);
      alert("AI background removal failed: " + e.message);
      setLoading(false);
      setStatusMsg("AI background removal failed");
    }
  };

  // 6. REMOVE BACKGROUND (SIMPLE COLOR RANGE)
  const handleSimpleRemoveBg = () => {
    if (!workingCanvas) return;
    setStatusMsg("Removing white background pixels...");

    // Parse hex
    const rMatch = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(simpleBgColor);
    if (!rMatch) {
      alert("Invalid color hex");
      return;
    }
    const targetRGB = [parseInt(rMatch[1], 16), parseInt(rMatch[2], 16), parseInt(rMatch[3], 16)];
    const tol = simpleBgTolerance;

    const ctx = workingCanvas.getContext("2d");
    const imgData = ctx.getImageData(0, 0, workingCanvas.width, workingCanvas.height);
    const data = imgData.data;

    for (let i = 0; i < data.length; i += 4) {
      const r = data[i];
      const g = data[i + 1];
      const b = data[i + 2];
      
      if (
        Math.abs(r - targetRGB[0]) < tol &&
        Math.abs(g - targetRGB[1]) < tol &&
        Math.abs(b - targetRGB[2]) < tol
      ) {
        data[i + 3] = 0; // Alpha 0
      }
    }

    ctx.putImageData(imgData, 0, 0);
    // Force state update
    const tempCanvas = document.createElement("canvas");
    tempCanvas.width = workingCanvas.width;
    tempCanvas.height = workingCanvas.height;
    tempCanvas.getContext("2d").putImageData(imgData, 0, 0);
    setWorkingCanvas(tempCanvas);

    appendPythonCode(
      `# Remove color range: RGB(${targetRGB.join(",")}) with tolerance=${tol}\nimg = cv2.remove_color_range(img, (${targetRGB.join(",")}), tolerance=${tol})`
    );
    setStatusMsg("Removed color range successfully");
  };

  // 7. INTERACTIVE INTERPRETER RUN
  const handleRunCode = async () => {
    if (!originalImage) return;
    setLoading(true);
    setStatusMsg("Running OpenCV Script Interpreter...");

    try {
      let canvas = document.createElement("canvas");
      canvas.width = originalImage.naturalWidth;
      canvas.height = originalImage.naturalHeight;
      let ctx = canvas.getContext("2d");
      ctx.drawImage(originalImage, 0, 0);

      const lines = codeText.split("\n");
      for (let index = 0; index < lines.length; index++) {
        let line = lines[index].trim();
        if (!line || line.startsWith("#") || line.startsWith("import") || line.startsWith("img = cv2.imread")) {
          continue;
        }

        // A. Flip
        const flipMatch = line.match(/cv2\.flip\(\s*(\w+)\s*,\s*(-?\d+)\s*\)/);
        if (flipMatch) {
          const val = parseInt(flipMatch[2], 10);
          const tempCanvas = document.createElement("canvas");
          tempCanvas.width = canvas.width;
          tempCanvas.height = canvas.height;
          const tempCtx = tempCanvas.getContext("2d");
          if (val === 1) {
            tempCtx.translate(canvas.width, 0);
            tempCtx.scale(-1, 1);
          } else if (val === 0) {
            tempCtx.translate(0, canvas.height);
            tempCtx.scale(1, -1);
          } else if (val === -1) {
            tempCtx.translate(canvas.width, canvas.height);
            tempCtx.scale(-1, -1);
          }
          tempCtx.drawImage(canvas, 0, 0);
          canvas = tempCanvas;
          ctx = canvas.getContext("2d");
          continue;
        }

        // B. Resize Exact
        const resizeExactMatch = line.match(/cv2\.resize\(\s*(\w+)\s*,\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*(?:,\s*interpolation\s*=\s*\w+)?\)/);
        if (resizeExactMatch) {
          const w = parseInt(resizeExactMatch[2], 10);
          const h = parseInt(resizeExactMatch[3], 10);
          if (w > 0 && h > 0) {
            const tempCanvas = document.createElement("canvas");
            tempCanvas.width = w;
            tempCanvas.height = h;
            const tempCtx = tempCanvas.getContext("2d");
            tempCtx.drawImage(canvas, 0, 0, w, h);
            canvas = tempCanvas;
            ctx = canvas.getContext("2d");
          }
          continue;
        }

        // C. Resize Scale
        const resizeScaleMatch = line.match(/cv2\.resize\(\s*(\w+)\s*,\s*\(\s*0\s*,\s*0\s*\)\s*,\s*fx\s*=\s*([0-9.]+)\s*,\s*fy\s*=\s*([0-9.]+)\s*(?:,\s*interpolation\s*=\s*\w+)?\)/);
        if (resizeScaleMatch) {
          const fx = parseFloat(resizeScaleMatch[2]);
          const fy = parseFloat(resizeScaleMatch[3]);
          if (fx > 0 && fy > 0) {
            const w = Math.round(canvas.width * fx);
            const h = Math.round(canvas.height * fy);
            const tempCanvas = document.createElement("canvas");
            tempCanvas.width = w;
            tempCanvas.height = h;
            const tempCtx = tempCanvas.getContext("2d");
            tempCtx.drawImage(canvas, 0, 0, w, h);
            canvas = tempCanvas;
            ctx = canvas.getContext("2d");
          }
          continue;
        }

        // D. Crop
        const cropMatch = line.match(/(?:\w+\s*=\s*)?(\w+)\[\s*(\d+)\s*:\s*(\d+)\s*,\s*(\d+)\s*:\s*(\d+)\s*\]/);
        if (cropMatch) {
          const y_start = parseInt(cropMatch[2], 10);
          const y_end = parseInt(cropMatch[3], 10);
          const x_start = parseInt(cropMatch[4], 10);
          const x_end = parseInt(cropMatch[5], 10);
          const w = x_end - x_start;
          const h = y_end - y_start;
          if (w > 0 && h > 0) {
            const tempCanvas = document.createElement("canvas");
            tempCanvas.width = w;
            tempCanvas.height = h;
            const tempCtx = tempCanvas.getContext("2d");
            tempCtx.drawImage(canvas, x_start, y_start, w, h, 0, 0, w, h);
            canvas = tempCanvas;
            ctx = canvas.getContext("2d");
          }
          continue;
        }

        // E. Rotate
        const rotateMatch = line.match(/cv2\.rotate\(\s*(\w+)\s*,\s*(cv2\.ROTATE_\w+)\s*\)/);
        if (rotateMatch) {
          const val = rotateMatch[2];
          let angle = 0;
          if (val.includes("ROTATE_90_CLOCKWISE")) angle = 90;
          else if (val.includes("ROTATE_180")) angle = 180;
          else if (val.includes("ROTATE_90_COUNTERCLOCKWISE")) angle = 270;
          if (angle > 0) {
            const tempCanvas = document.createElement("canvas");
            if (angle === 90 || angle === 270) {
              tempCanvas.width = canvas.height;
              tempCanvas.height = canvas.width;
            } else {
              tempCanvas.width = canvas.width;
              tempCanvas.height = canvas.height;
            }
            const tempCtx = tempCanvas.getContext("2d");
            if (angle === 90) {
              tempCtx.translate(canvas.height, 0);
              tempCtx.rotate(Math.PI / 2);
            } else if (angle === 180) {
              tempCtx.translate(canvas.width, canvas.height);
              tempCtx.rotate(Math.PI);
            } else if (angle === 270) {
              tempCtx.translate(0, canvas.width);
              tempCtx.rotate(-Math.PI / 2);
            }
            tempCtx.drawImage(canvas, 0, 0);
            canvas = tempCanvas;
            ctx = canvas.getContext("2d");
          }
          continue;
        }

        // F. Remove Background AI
        if (line.includes("remove_bg") || line.includes("cv2.remove_bg")) {
          const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
          const fileObj = new File([blob], "image.png", { type: "image/png" });
          const bgRemovedBlob = await removeBgApi(fileObj);
          const imgObj = await new Promise((resolve, reject) => {
            const im = new Image();
            im.onload = () => resolve(im);
            im.onerror = reject;
            im.src = URL.createObjectURL(bgRemovedBlob);
          });
          const tempCanvas = document.createElement("canvas");
          tempCanvas.width = imgObj.width;
          tempCanvas.height = imgObj.height;
          tempCanvas.getContext("2d").drawImage(imgObj, 0, 0);
          canvas = tempCanvas;
          ctx = canvas.getContext("2d");
          continue;
        }

        // G. Remove Background Color Range
        const colorRangeMatch = line.match(/remove_color_range\(\s*(\w+)\s*,\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)\s*,\s*tolerance\s*=\s*(\d+)\s*\)/);
        if (colorRangeMatch) {
          const tr = parseInt(colorRangeMatch[2], 10);
          const tg = parseInt(colorRangeMatch[3], 10);
          const tb = parseInt(colorRangeMatch[4], 10);
          const tolerance = parseInt(colorRangeMatch[5], 10);

          const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
          const d = imgData.data;
          for (let i = 0; i < d.length; i += 4) {
            if (
              Math.abs(d[i] - tr) < tolerance &&
              Math.abs(d[i + 1] - tg) < tolerance &&
              Math.abs(d[i + 2] - tb) < tolerance
            ) {
              d[i + 3] = 0;
            }
          }
          ctx.putImageData(imgData, 0, 0);
          continue;
        }
      }

      setWorkingCanvas(canvas);
      setCropCoords({ x_start: 0, y_start: 0, x_end: canvas.width, y_end: canvas.height });
      setStatusMsg("Successfully executed custom python cv2 code!");
    } catch (err) {
      console.error(err);
      setStatusMsg("Code Execution Error: " + err.message);
    } finally {
      setLoading(false);
    }
  };

  // SAVE & EXPORT
  const handleSave = () => {
    if (!workingCanvas) return;
    setStatusMsg("Exporting manipulated image...");

    workingCanvas.toBlob((blob) => {
      if (blob) {
        const modifiedFile = new File([blob], imageFile.name, {
          type: "image/png",
          lastModified: Date.now(),
        });
        onSave(modifiedFile);
        onClose();
      } else {
        alert("Failed to export image canvas");
      }
    }, "image/png");
  };

  return (
    <div
      style={{
        position: "fixed",
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        background: "rgba(0, 0, 0, 0.75)",
        backdropFilter: "blur(4px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        zIndex: 1000,
        fontFamily: "var(--font-body)",
      }}
    >
      <div
        style={{
          width: "90%",
          maxWidth: "1100px",
          height: "85vh",
          background: "#1E1E24",
          borderRadius: "16px",
          border: "1px solid #33333C",
          boxShadow: "0 20px 45px rgba(0, 0, 0, 0.5)",
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          color: "#E2E8F0",
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: "16px 24px",
            borderBottom: "1px solid #2D2D37",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            background: "#16161A",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
            <span
              style={{
                fontFamily: "var(--font-display)",
                fontWeight: 700,
                fontSize: "16px",
                textTransform: "uppercase",
                letterSpacing: "0.08em",
                color: "#daa520",
              }}
            >
              CREO OpenCV Image Studio
            </span>
            <span
              style={{
                fontSize: "11px",
                padding: "2px 8px",
                background: "#2D2D37",
                borderRadius: "4px",
                color: "#A0AEC0",
                fontFamily: "monospace",
              }}
            >
              {workingCanvas ? `${workingCanvas.width}x${workingCanvas.height}` : "0x0"}
            </span>
          </div>

          <button
            onClick={onClose}
            style={{
              background: "none",
              border: "none",
              color: "#A0AEC0",
              fontSize: "20px",
              cursor: "pointer",
              transition: "color 0.2s",
            }}
            onMouseEnter={(e) => (e.target.style.color = "#FFF")}
            onMouseLeave={(e) => (e.target.style.color = "#A0AEC0")}
          >
            ✕
          </button>
        </div>

        {/* Content Body */}
        <div style={{ flex: 1, display: "flex", overflow: "hidden" }}>
          
          {/* LEFT: Canvas workspace */}
          <div
            style={{
              flex: "1 1 60%",
              background: "#121214",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              padding: "20px",
              overflow: "auto",
              position: "relative",
            }}
          >
            {loading && (
              <div
                style={{
                  position: "absolute",
                  top: 0,
                  left: 0,
                  right: 0,
                  bottom: 0,
                  background: "rgba(0,0,0,0.5)",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center",
                  zIndex: 10,
                  gap: "10px",
                }}
              >
                <div className="spinner" style={{ width: "32px", height: "32px", borderTopColor: "#daa520" }} />
                <span style={{ fontSize: "14px", fontWeight: 600 }}>Executing...</span>
              </div>
            )}
            
            <div
              style={{
                maxWidth: "100%",
                maxHeight: "100%",
                boxShadow: "0 10px 30px rgba(0,0,0,0.3)",
                borderRadius: "4px",
                overflow: "hidden",
                // Checkerboard pattern
                backgroundImage: "repeating-conic-gradient(#26262b 0% 25%, #1c1c1f 0% 50%)",
                backgroundSize: "20px 20px",
                display: "flex",
              }}
            >
              <canvas
                ref={displayCanvasRef}
                style={{
                  maxWidth: "100%",
                  maxHeight: "60vh",
                  objectFit: "contain",
                  display: "block",
                }}
              />
            </div>
          </div>

          {/* RIGHT: Sidebar controls + code console */}
          <div
            style={{
              flex: "0 0 40%",
              width: "40%",
              borderLeft: "1px solid #2D2D37",
              background: "#16161A",
              display: "flex",
              flexDirection: "column",
              overflow: "hidden",
            }}
          >
            {/* Tabs header */}
            <div
              style={{
                display: "flex",
                background: "#0E0E10",
                borderBottom: "1px solid #2D2D37",
              }}
            >
              <button
                onClick={() => setActiveTab("visual")}
                style={{
                  flex: 1,
                  padding: "12px",
                  background: activeTab === "visual" ? "#16161A" : "none",
                  border: "none",
                  borderBottom: activeTab === "visual" ? "2px solid #daa520" : "2px solid transparent",
                  color: activeTab === "visual" ? "#FFF" : "#A0AEC0",
                  fontWeight: 600,
                  fontSize: "13px",
                  cursor: "pointer",
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                }}
              >
                Visual Toolkit
              </button>
              <button
                onClick={() => setActiveTab("code")}
                style={{
                  flex: 1,
                  padding: "12px",
                  background: activeTab === "code" ? "#16161A" : "none",
                  border: "none",
                  borderBottom: activeTab === "code" ? "2px solid #daa520" : "2px solid transparent",
                  color: activeTab === "code" ? "#FFF" : "#A0AEC0",
                  fontWeight: 600,
                  fontSize: "13px",
                  cursor: "pointer",
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                }}
              >
                OpenCV Python Console
              </button>
            </div>

            {/* Tab contents */}
            <div style={{ flex: 1, overflowY: "auto", padding: "20px" }}>
              {activeTab === "visual" ? (
                <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                  
                  {/* FLIP GROUP */}
                  <div>
                    <h4 style={{ fontSize: "12px", fontWeight: 700, color: "#daa520", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "10px" }}>
                      1. cv2.flip
                    </h4>
                    <div style={{ display: "flex", gap: "8px" }}>
                      <button
                        onClick={() => handleFlip(1)}
                        style={actionBtnStyle}
                        onMouseEnter={hoverActionBtn}
                        onMouseLeave={leaveActionBtn}
                      >
                        Horizontal (1)
                      </button>
                      <button
                        onClick={() => handleFlip(0)}
                        style={actionBtnStyle}
                        onMouseEnter={hoverActionBtn}
                        onMouseLeave={leaveActionBtn}
                      >
                        Vertical (0)
                      </button>
                      <button
                        onClick={() => handleFlip(-1)}
                        style={actionBtnStyle}
                        onMouseEnter={hoverActionBtn}
                        onMouseLeave={leaveActionBtn}
                      >
                        Both (-1)
                      </button>
                    </div>
                  </div>

                  {/* ROTATE GROUP */}
                  <div>
                    <h4 style={{ fontSize: "12px", fontWeight: 700, color: "#daa520", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "10px" }}>
                      2. cv2.rotate
                    </h4>
                    <div style={{ display: "flex", gap: "8px" }}>
                      <button
                        onClick={() => handleRotate(90)}
                        style={actionBtnStyle}
                        onMouseEnter={hoverActionBtn}
                        onMouseLeave={leaveActionBtn}
                      >
                        90° CW
                      </button>
                      <button
                        onClick={() => handleRotate(180)}
                        style={actionBtnStyle}
                        onMouseEnter={hoverActionBtn}
                        onMouseLeave={leaveActionBtn}
                      >
                        180°
                      </button>
                      <button
                        onClick={() => handleRotate(270)}
                        style={actionBtnStyle}
                        onMouseEnter={hoverActionBtn}
                        onMouseLeave={leaveActionBtn}
                      >
                        90° CCW
                      </button>
                    </div>
                  </div>

                  {/* CROP SPLICING GROUP */}
                  <div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
                      <h4 style={{ fontSize: "12px", fontWeight: 700, color: "#daa520", textTransform: "uppercase", letterSpacing: "0.05em", margin: 0 }}>
                        3. Crop Slicing [y:y, x:x]
                      </h4>
                      <button
                        onClick={handleCrop}
                        style={{
                          background: "#daa520",
                          border: "none",
                          color: "#111",
                          padding: "4px 10px",
                          borderRadius: "4px",
                          fontSize: "11px",
                          fontWeight: 700,
                          cursor: "pointer",
                        }}
                      >
                        Apply Crop
                      </button>
                    </div>
                    {workingCanvas && (
                      <div style={{ background: "#222", padding: "12px", borderRadius: "8px", border: "1px solid #333", fontSize: "12px" }}>
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px", marginBottom: "8px" }}>
                          <div>
                            <label style={labelStyle}>X Start: {cropCoords.x_start}px</label>
                            <input
                              type="range"
                              min="0"
                              max={workingCanvas.width}
                              value={cropCoords.x_start}
                              onChange={(e) => {
                                const val = Math.min(parseInt(e.target.value, 10), cropCoords.x_end - 1);
                                setCropCoords((prev) => ({ ...prev, x_start: val }));
                              }}
                              style={{ width: "100%", accentColor: "#daa520" }}
                            />
                          </div>
                          <div>
                            <label style={labelStyle}>X End: {cropCoords.x_end}px</label>
                            <input
                              type="range"
                              min="1"
                              max={workingCanvas.width}
                              value={cropCoords.x_end}
                              onChange={(e) => {
                                const val = Math.max(parseInt(e.target.value, 10), cropCoords.x_start + 1);
                                setCropCoords((prev) => ({ ...prev, x_end: val }));
                              }}
                              style={{ width: "100%", accentColor: "#daa520" }}
                            />
                          </div>
                        </div>
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                          <div>
                            <label style={labelStyle}>Y Start: {cropCoords.y_start}px</label>
                            <input
                              type="range"
                              min="0"
                              max={workingCanvas.height}
                              value={cropCoords.y_start}
                              onChange={(e) => {
                                const val = Math.min(parseInt(e.target.value, 10), cropCoords.y_end - 1);
                                setCropCoords((prev) => ({ ...prev, y_start: val }));
                              }}
                              style={{ width: "100%", accentColor: "#daa520" }}
                            />
                          </div>
                          <div>
                            <label style={labelStyle}>Y End: {cropCoords.y_end}px</label>
                            <input
                              type="range"
                              min="1"
                              max={workingCanvas.height}
                              value={cropCoords.y_end}
                              onChange={(e) => {
                                const val = Math.max(parseInt(e.target.value, 10), cropCoords.y_start + 1);
                                setCropCoords((prev) => ({ ...prev, y_end: val }));
                              }}
                              style={{ width: "100%", accentColor: "#daa520" }}
                            />
                          </div>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* RESIZE GROUP */}
                  <div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
                      <h4 style={{ fontSize: "12px", fontWeight: 700, color: "#daa520", textTransform: "uppercase", letterSpacing: "0.05em", margin: 0 }}>
                        4. cv2.resize
                      </h4>
                      <button
                        onClick={handleResize}
                        style={{
                          background: "#daa520",
                          border: "none",
                          color: "#111",
                          padding: "4px 10px",
                          borderRadius: "4px",
                          fontSize: "11px",
                          fontWeight: 700,
                          cursor: "pointer",
                        }}
                      >
                        Apply Resize
                      </button>
                    </div>

                    <div style={{ background: "#222", padding: "12px", borderRadius: "8px", border: "1px solid #333", fontSize: "12px" }}>
                      <div style={{ display: "flex", gap: "10px", marginBottom: "12px" }}>
                        <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer" }}>
                          <input
                            type="radio"
                            name="resize_mode"
                            checked={resizeMode === "exact"}
                            onChange={() => setResizeMode("exact")}
                            style={{ accentColor: "#daa520" }}
                          />
                          Exact Size (W, H)
                        </label>
                        <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer" }}>
                          <input
                            type="radio"
                            name="resize_mode"
                            checked={resizeMode === "scale"}
                            onChange={() => setResizeMode("scale")}
                            style={{ accentColor: "#daa520" }}
                          />
                          Scale Factors (fx, fy)
                        </label>
                      </div>

                      {resizeMode === "exact" ? (
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                          <div>
                            <label style={labelStyle}>Width (px)</label>
                            <input
                              type="number"
                              value={resizeWidth}
                              onChange={(e) => setResizeWidth(e.target.value)}
                              style={inputStyle}
                            />
                          </div>
                          <div>
                            <label style={labelStyle}>Height (px)</label>
                            <input
                              type="number"
                              value={resizeHeight}
                              onChange={(e) => setResizeHeight(e.target.value)}
                              style={inputStyle}
                            />
                          </div>
                        </div>
                      ) : (
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                          <div>
                            <label style={labelStyle}>Scale X (fx)</label>
                            <input
                              type="number"
                              step="0.05"
                              value={resizeScaleX}
                              onChange={(e) => setResizeScaleX(e.target.value)}
                              style={inputStyle}
                            />
                          </div>
                          <div>
                            <label style={labelStyle}>Scale Y (fy)</label>
                            <input
                              type="number"
                              step="0.05"
                              value={resizeScaleY}
                              onChange={(e) => setResizeScaleY(e.target.value)}
                              style={inputStyle}
                            />
                          </div>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* REMOVE BACKGROUND GROUP */}
                  <div>
                    <h4 style={{ fontSize: "12px", fontWeight: 700, color: "#daa520", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "10px" }}>
                      5. Background Removal
                    </h4>
                    <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                      <button
                        onClick={handleAiRemoveBg}
                        disabled={loading}
                        style={{
                          width: "100%",
                          padding: "10px",
                          background: "#00539F",
                          border: "none",
                          color: "#FFF",
                          borderRadius: "4px",
                          fontWeight: 700,
                          fontSize: "12px",
                          cursor: "pointer",
                          transition: "background 0.2s",
                        }}
                      >
                        Run Server AI Background Removal (rembg)
                      </button>

                      <div style={{ background: "#222", padding: "12px", borderRadius: "8px", border: "1px solid #333", fontSize: "12px" }}>
                        <p style={{ fontWeight: 600, marginBottom: "8px", fontSize: "11px", color: "#A0AEC0" }}>
                          Color-Keying Removal (Simple White BG Removal)
                        </p>
                        <div style={{ display: "flex", gap: "8px", alignItems: "center", marginBottom: "8px" }}>
                          <input
                            type="color"
                            value={simpleBgColor}
                            onChange={(e) => setSimpleBgColor(e.target.value)}
                            style={{ border: "none", width: "32px", height: "32px", background: "none", cursor: "pointer" }}
                          />
                          <span style={{ fontSize: "11px", fontFamily: "monospace" }}>{simpleBgColor}</span>
                          <span style={{ flex: 1 }} />
                          <button
                            onClick={handleSimpleRemoveBg}
                            style={{
                              background: "#333",
                              border: "1px solid #444",
                              color: "#FFF",
                              padding: "4px 8px",
                              borderRadius: "4px",
                              fontSize: "11px",
                              cursor: "pointer",
                            }}
                          >
                            Remove Color
                          </button>
                        </div>
                        <div style={{ display: "flex", flexDirection: "column" }}>
                          <label style={{ ...labelStyle, display: "flex", justifyContent: "space-between" }}>
                            <span>Tolerance</span>
                            <span>{simpleBgTolerance}</span>
                          </label>
                          <input
                            type="range"
                            min="5"
                            max="100"
                            value={simpleBgTolerance}
                            onChange={(e) => setSimpleBgTolerance(parseInt(e.target.value, 10))}
                            style={{ width: "100%", accentColor: "#daa520" }}
                          />
                        </div>
                      </div>
                    </div>
                  </div>

                </div>
              ) : (
                <div style={{ height: "100%", display: "flex", flexDirection: "column", gap: "10px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <span style={{ fontSize: "11px", color: "#A0AEC0", textTransform: "uppercase", fontWeight: 700, letterSpacing: "0.05em" }}>
                      python-cv2 Command console
                    </span>
                    <button
                      onClick={handleRunCode}
                      disabled={loading}
                      style={{
                        background: "#daa520",
                        border: "none",
                        color: "#111",
                        padding: "6px 14px",
                        borderRadius: "100px",
                        fontSize: "12px",
                        fontWeight: 700,
                        cursor: "pointer",
                      }}
                    >
                      Run Python cv2 Code
                    </button>
                  </div>

                  <textarea
                    value={codeText}
                    onChange={(e) => setCodeText(e.target.value)}
                    style={{
                      flex: 1,
                      minHeight: "35vh",
                      background: "#0E0E10",
                      color: "#4AF626", // Retro terminal green
                      border: "1px solid #2D2D37",
                      borderRadius: "6px",
                      padding: "12px",
                      fontFamily: "Consolas, Monaco, monospace",
                      fontSize: "12px",
                      lineHeight: "1.6",
                      resize: "none",
                      outline: "none",
                    }}
                  />
                  
                  <div style={{ fontSize: "11px", color: "#A0AEC0", padding: "4px" }}>
                    <p style={{ fontWeight: 600, marginBottom: "4px" }}>Supported API patterns:</p>
                    <ul style={{ margin: 0, paddingLeft: "15px" }}>
                      <li><code>img = cv2.flip(img, [1|0|-1])</code></li>
                      <li><code>img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)</code></li>
                      <li><code>img = cv2.resize(img, (width, height))</code></li>
                      <li><code>img = cv2.resize(img, (0, 0), fx=scale_x, fy=scale_y)</code></li>
                      <li><code>img = img[y_start:y_end, x_start:x_end]</code></li>
                      <li><code>img = cv2.remove_bg(img)</code></li>
                    </ul>
                  </div>
                </div>
              )}
            </div>

            {/* Console Log status bar */}
            <div
              style={{
                padding: "8px 16px",
                background: "#0E0E10",
                borderTop: "1px solid #2D2D37",
                fontSize: "11px",
                fontFamily: "monospace",
                color: statusMsg.toLowerCase().includes("error") ? "#EF4444" : "#A0AEC0",
                whiteSpace: "nowrap",
                overflow: "hidden",
                textOverflow: "ellipsis",
              }}
            >
              {statusMsg ? `> ${statusMsg}` : "> Idle"}
            </div>

            {/* Actions footer */}
            <div
              style={{
                padding: "16px 20px",
                borderTop: "1px solid #2D2D37",
                display: "flex",
                gap: "12px",
                background: "#16161A",
              }}
            >
              <button
                onClick={onClose}
                style={{
                  flex: 1,
                  padding: "10px",
                  background: "none",
                  border: "1px solid #444",
                  borderRadius: "4px",
                  color: "#E2E8F0",
                  cursor: "pointer",
                  fontSize: "12px",
                  textTransform: "uppercase",
                  fontWeight: 600,
                }}
              >
                Discard
              </button>
              <button
                onClick={handleSave}
                style={{
                  flex: 1,
                  padding: "10px",
                  background: "#48BB78",
                  border: "none",
                  borderRadius: "4px",
                  color: "#111",
                  fontWeight: 700,
                  cursor: "pointer",
                  fontSize: "12px",
                  textTransform: "uppercase",
                }}
              >
                Apply Changes
              </button>
            </div>

          </div>

        </div>
      </div>
    </div>
  );
}

// Inline component styles
const actionBtnStyle = {
  flex: 1,
  padding: "8px 12px",
  background: "#222225",
  border: "1px solid #333338",
  borderRadius: "4px",
  color: "#E2E8F0",
  fontSize: "11px",
  fontWeight: 600,
  cursor: "pointer",
  transition: "all 0.15s",
};

const hoverActionBtn = (e) => {
  e.target.style.background = "#2D2D35";
  e.target.style.borderColor = "#daa520";
};

const leaveActionBtn = (e) => {
  e.target.style.background = "#222225";
  e.target.style.borderColor = "#333338";
};

const labelStyle = {
  display: "block",
  fontSize: "10px",
  color: "#A0AEC0",
  marginBottom: "4px",
  fontWeight: 600,
  textTransform: "uppercase",
  letterSpacing: "0.02em",
};

const inputStyle = {
  width: "100%",
  padding: "8px",
  background: "#121214",
  color: "#FFF",
  border: "1px solid #333",
  borderRadius: "4px",
  outline: "none",
};
