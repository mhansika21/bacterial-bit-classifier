export async function downloadPdfReport(result, fileName) {
  const { jsPDF } = await import('jspdf');
  const doc = new jsPDF({ unit: 'mm', format: 'a4' });
  const margin = 18;
  const width = 210 - margin * 2;
  const bottom = 279;
  let y = margin;

  function ensureSpace(height) {
    if (y + height > bottom) {
      doc.addPage();
      y = margin;
    }
  }

  function text(value, size = 11, bold = false) {
    doc.setFont('helvetica', bold ? 'bold' : 'normal');
    doc.setFontSize(size);
    const lines = doc.splitTextToSize(String(value ?? '-'), width);
    const lineHeight = size * 0.48;
    for (const line of lines) {
      ensureSpace(lineHeight);
      doc.text(line, margin, y + lineHeight * 0.78);
      y += lineHeight;
    }
    y += 2;
  }

  function heading(value) {
    y += 3;
    ensureSpace(15);
    doc.setTextColor(15, 118, 110);
    text(value, 14, true);
    doc.setTextColor(24, 33, 47);
  }

  doc.setTextColor(15, 118, 110);
  text('BiT Bacterial Classifier', 20, true);
  doc.setTextColor(24, 33, 47);
  text('Classification report', 14, true);
  text('Source file: ' + (fileName || 'Unknown'));
  text('Exported: ' + new Date().toISOString());
  text('Mode: ' + (result.mode || 'Unknown'));

  heading('Ranked predictions');
  for (const [index, item] of (result.top3 || []).entries()) {
    const confidence = Number(item.confidence);
    const score = Number.isFinite(confidence) ? (confidence * 100).toFixed(1) + '%' : 'Unknown';
    text((index + 1) + '. ' + (item.species || 'Unknown') + ' - ' + score);
  }

  if (result.clinical_info) {
    const info = result.clinical_info;
    heading('Species metadata');
    text('Gram type: ' + (info.gram_type || '-'));
    text('Genus: ' + (info.genus || '-'));
    text('Sites: ' + (info.infection_sites?.join(', ') || '-'));
    text('Antibiotics: ' + (info.antibiotics?.join(', ') || '-'));
    if (info.notes) text('Notes: ' + info.notes);
  }
  heading('Analysis details');
  text('Focus score: ' + (result.focus_score ?? '-'));
  text('Latency: ' + (result.inference_time_ms ?? '-') + ' ms');
  text(result.disclaimer || 'Academic prototype only; not for clinical diagnosis.', 10);

  if (result.heatmap_url?.startsWith('data:image/png;base64,')) {
    try {
      const image = doc.getImageProperties(result.heatmap_url);
      const scale = Math.min(width / image.width, 95 / image.height);
      const imageWidth = image.width * scale;
      const imageHeight = image.height * scale;
      ensureSpace(imageHeight + 20);
      heading('Grad-CAM preview');
      doc.addImage(result.heatmap_url, 'PNG', margin, y, imageWidth, imageHeight);
    } catch {
      text('Heatmap preview could not be included.', 10);
    }
  }
  const baseName = (fileName || 'classification').replace(/\.[^.]+$/, '');
  doc.save(baseName + '-report.pdf');
}
