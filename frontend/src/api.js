const API_BASE = "http://127.0.0.1:8000";

export async function extractSpec(formData) {
  const res = await fetch(`${API_BASE}/extract`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    throw new Error("Extraction failed");
  }

  return await res.json();
}

export async function generateImages(spec, productFiles, logoFile, token) {
  const formData = new FormData();
  formData.append("spec", JSON.stringify(spec));

  // Handle single file (legacy) or array of files
  const products = Array.isArray(productFiles) ? productFiles : [productFiles];

  if (products[0]) formData.append("product_image", products[0]);
  if (products[1]) formData.append("product_image_2", products[1]);
  if (products[2]) formData.append("product_image_3", products[2]);

  formData.append("logo_image", logoFile);

  const headers = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}/generate-images`, {
    method: "POST",
    headers: headers,
    body: formData
  });

  if (!res.ok) {
    throw new Error("Image generation failed");
  }

  return await res.json();
}

export async function generateAiImage(prompt) {
  const formData = new FormData();
  formData.append("prompt", prompt);

  const res = await fetch(`${API_BASE}/ai-generate`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Unknown Error" }));
    throw new Error(err.detail || "AI Generation failed");
  }

  // It returns binary image blob
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

// Live compliance score (0-100) for a spec in progress — fast, no image work.
export async function checkCompliance(spec) {
  const formData = new FormData();
  formData.append("spec", JSON.stringify(spec));
  const res = await fetch(`${API_BASE}/compliance-check`, { method: "POST", body: formData });
  if (!res.ok) throw new Error("Compliance check failed");
  return await res.json();
}

// Compliance-verified headline + subhead suggestions for a category/mood.
export async function suggestHeadlines(category = "food", mood = null) {
  const formData = new FormData();
  formData.append("category", category);
  if (mood) formData.append("mood", mood);
  const res = await fetch(`${API_BASE}/suggest-headlines`, { method: "POST", body: formData });
  if (!res.ok) throw new Error("Headline suggestion failed");
  return await res.json();
}

// Classical-CV analysis of an image (quality, colours, harmony, saliency, faces).
export async function cvAnalyze(imageFile) {
  const formData = new FormData();
  formData.append("image", imageFile);
  const res = await fetch(`${API_BASE}/cv-analyze`, { method: "POST", body: formData });
  if (!res.ok) throw new Error("CV analysis failed");
  return await res.json();
}

export async function generateVariations(spec, productFiles, logoFile, token) {
  const formData = new FormData();
  formData.append("spec", JSON.stringify(spec));

  const products = Array.isArray(productFiles) ? productFiles : [productFiles];
  if (products[0]) formData.append("product_image", products[0]);
  if (products[1]) formData.append("product_image_2", products[1]);
  if (products[2]) formData.append("product_image_3", products[2]);

  formData.append("logo_image", logoFile);

  const headers = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}/generate-variations`, {
    method: "POST",
    headers: headers,
    body: formData
  });

  if (!res.ok) {
    throw new Error("Variations generation failed");
  }

  return await res.json();
}

export async function removeBgApi(imageFile) {
  const formData = new FormData();
  formData.append("image", imageFile);

  const res = await fetch(`${API_BASE}/remove-bg`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    throw new Error("Background removal failed");
  }

  return await res.blob();
}

