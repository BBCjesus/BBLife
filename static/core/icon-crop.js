(() => {
  'use strict';
  const dialog = document.querySelector('[data-icon-crop]');
  if (!dialog) return;
  const canvas = dialog.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const zoom = dialog.querySelector('[data-crop-zoom]');
  const status = document.querySelector('[data-icon-status]');
  const form = status.closest('form');
  const accepted = new Map();
  let active = null;
  let image = null;
  let offsetX = 0, offsetY = 0, drag = null;
  const assign = (input, file) => {
    const transfer = new DataTransfer();
    if (file) transfer.items.add(file);
    input.files = transfer.files;
  };
  const limits = () => {
    const scale = Math.max(320 / image.width, 320 / image.height) * Number(zoom.value);
    return {width: image.width * scale, height: image.height * scale};
  };
  const draw = () => {
    const {width, height} = limits();
    offsetX = Math.max(-(width - 320) / 2, Math.min((width - 320) / 2, offsetX));
    offsetY = Math.max(-(height - 320) / 2, Math.min((height - 320) / 2, offsetY));
    ctx.clearRect(0, 0, 320, 320);
    ctx.drawImage(image, (320 - width) / 2 + offsetX, (320 - height) / 2 + offsetY, width, height);
  };
  const close = () => {
    if (active) assign(active.input, accepted.get(active.input)?.file);
    active = null; image = null; drag = null;
    dialog.close();
  };
  for (const kind of ['brand', 'habit', 'avatar']) {
    const input = document.querySelector(`[name="${kind}_upload"]`);
    const reset = document.querySelector(`[name="reset_${kind}"]`);
    const preview = document.querySelector(`[data-icon-preview="${kind}"]`);
    const saved = preview.getAttribute('src') || '';
    const showPreview = (source) => {
      preview.hidden = !source;
      if (source) preview.src = source;
      const fallback = preview.parentElement.querySelector('[data-avatar-fallback]');
      if (fallback) fallback.hidden = Boolean(source);
    };
    reset.addEventListener('change', () => {
      input.disabled = reset.checked;
      showPreview(reset.checked ? preview.dataset.defaultIcon : (accepted.get(input)?.preview || saved));
      status.textContent = '预览已更新，尚未保存。';
    });
    input.addEventListener('change', async () => {
      const file = input.files[0];
      if (!file) return;
      const url = URL.createObjectURL(file);
      try {
        if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type) || file.size > 2 * 1024 * 1024) throw new Error();
        const loaded = new Image();
        loaded.src = url;
        await loaded.decode();
        if (loaded.width > 2048 || loaded.height > 2048) throw new Error();
        image = loaded;
        active = {input, reset, preview, showPreview};
        zoom.value = '1'; offsetX = offsetY = 0;
        canvas.style.borderRadius = kind === 'brand' ? '0' : '50%';
        draw();
        dialog.showModal();
        status.textContent = '已选新图片，请确认裁剪；尚未保存。';
      } catch {
        assign(input, accepted.get(input)?.file);
        status.textContent = '请选择有效的 PNG、JPEG 或 WebP 静态图片，最大 2 MiB，宽高不超过 2048 像素。原预览已保留。';
      } finally {
        URL.revokeObjectURL(url);
      }
    });
  }
  zoom.addEventListener('input', draw);
  dialog.querySelector('[data-crop-center]').addEventListener('click', () => { zoom.value = '1'; offsetX = offsetY = 0; draw(); });
  canvas.addEventListener('pointerdown', event => {
    drag = {x: event.clientX, y: event.clientY, offsetX, offsetY};
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener('pointermove', event => {
    if (!drag) return;
    const factor = 320 / canvas.getBoundingClientRect().width;
    offsetX = drag.offsetX + (event.clientX - drag.x) * factor;
    offsetY = drag.offsetY + (event.clientY - drag.y) * factor;
    draw();
  });
  canvas.addEventListener('pointerup', () => { drag = null; });
  canvas.addEventListener('pointercancel', () => { drag = null; });
  const cancel = () => {
    close();
    status.textContent = accepted.size ? '已取消本次裁剪，保留上一次预览；已有预览修改尚未保存。' : '已取消裁剪，保留原图。';
  };
  dialog.addEventListener('cancel', event => { event.preventDefault(); cancel(); });
  dialog.querySelector('[data-crop-cancel]').addEventListener('click', cancel);
  dialog.querySelector('[data-crop-confirm]').addEventListener('click', () => {
    const output = document.createElement('canvas');
    output.width = output.height = 256;
    output.getContext('2d').drawImage(canvas, 0, 0, 256, 256);
    const selection = active;
    output.toBlob(blob => {
      if (!blob || active !== selection) return;
      const file = new File([blob], 'cropped-icon.png', {type: 'image/png'});
      const preview = output.toDataURL('image/png');
      accepted.set(selection.input, {file, preview});
      assign(selection.input, file);
      selection.input.disabled = false;
      selection.reset.checked = false;
      selection.showPreview(preview);
      status.textContent = '裁剪预览已更新，尚未保存。点击“保存个性化设置”后生效。';
      close();
    }, 'image/png');
  });
  form.addEventListener('submit', event => {
    if (active) { event.preventDefault(); status.textContent = '请先确认或取消裁剪。'; }
  });
})();
