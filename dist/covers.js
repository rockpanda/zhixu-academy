function courseArt(course) {
  const fallback = art(course.art);
  const firstVideo = course.chapters.find(chapter => chapter.kind === 'video');
  const firstSlides = course.chapters.find(chapter => chapter.kind === 'slides' && chapter.asset);
  const slidesReady = firstSlides && S.renditions?.[firstSlides.asset]?.kind === 'slides'
    && S.renditions[firstSlides.asset].pages > 0;
  const slideCover = slidesReady
    ? `/api/stream/${encodeURIComponent(firstSlides.asset)}/page-1.jpg` : '';
  const asset = course.cover || firstVideo?.poster;
  const video = firstVideo?.asset ? '/api/media/' + encodeURIComponent(firstVideo.asset) : firstVideo?.src;
  if (!asset && !video && !slideCover) return fallback;
  const sample = /^assets\/[a-z-]+\.webm$/.test(firstVideo?.src || '')
    ? firstVideo.src.replace(/\.webm$/, '.jpg') : '';
  // Prefer an explicit cover, then video poster/frame, then the first PPT page.
  return fallback + `<img class="course-cover-photo" alt="" hidden
    data-cover-asset="${esc(asset || '')}" data-cover-sample="${esc(sample)}"
    data-cover-rendered="${S.renditions?.[firstVideo?.asset]?.kind==='video'?esc(firstVideo.asset):''}"
    data-cover-slide="${esc(slideCover)}" data-cover-video="${esc(video || '')}"
    data-video-asset="${esc(firstVideo?.asset || '')}">`;
}

const coverEditorEnabled = () => !connected || connected.supportsCovers;

async function mediaObjectUrl(asset, src) {
  if (!asset) return mediaUrl(src);
  if (connected) return '/api/media/' + encodeURIComponent(asset);
  const blob = await getBlob(asset);
  if (!blob) throw Error('找不到本地媒体文件。');
  return URL.createObjectURL(blob);
}

function releaseMediaUrl(url) {
  if (url?.startsWith('blob:')) URL.revokeObjectURL(url);
}

function captureVideoFrame(url, requested = null) {
  return new Promise((resolve, reject) => {
    const video = document.createElement('video');
    let target = null;
    let done = false;
    let drawing = false;

    function complete(error, blob) {
      if (done) return;
      done = true;
      clearTimeout(timer);
      video.onloadedmetadata = video.onloadeddata = video.onseeked = video.onerror = null;
      video.removeAttribute('src');
      video.load();
      if (error) reject(error);
      else resolve(blob);
    }

    function drawFrame() {
      if (done || drawing || target === null || video.seeking || video.readyState < 2 ||
          Math.abs(video.currentTime - target) > .12 || !video.videoWidth) return;
      drawing = true;
      try {
        const canvas = document.createElement('canvas');
        const scale = Math.min(1, 720 / video.videoWidth, 720 / video.videoHeight);
        canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
        canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
        canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
        canvas.toBlob(blob => complete(blob ? null : Error('未能生成视频封面。'), blob), 'image/jpeg', .86);
      } catch {
        complete(Error('当前浏览器无法截取这个视频。'));
      }
    }

    const timer = setTimeout(() => complete(Error('抽帧超时，可重试或上传封面。')), 9000);
    video.preload = 'auto';
    video.muted = true;
    video.playsInline = true;
    video.onloadedmetadata = () => {
      const duration = video.duration;
      if (!Number.isFinite(duration) || duration <= 0) {
        complete(Error('无法读取视频时长。'));
        return;
      }
      if (requested !== null && (requested < 0 || requested >= duration)) {
        complete(Error('取帧时间须小于视频时长。'));
        return;
      }
      target = Math.min(requested ?? Math.min(5, duration * .1), Math.max(0, duration - .02));
      video.currentTime = target;
      drawFrame();
    };
    video.onloadeddata = video.onseeked = drawFrame;
    video.onerror = () => complete(Error('无法读取视频画面。'));
    video.src = url;
  });
}

function showCoverImage(image, url) {
  return new Promise(resolve => {
    image.onload = () => {
      image.hidden = false;
      image.onload = image.onerror = null;
      resolve(true);
    };
    image.onerror = () => {
      image.onload = image.onerror = null;
      resolve(false);
    };
    image.src = url;
  });
}

async function loadCoverImage(image) {
  const {coverAsset, coverSample, coverRendered, coverSlide, coverVideo, videoAsset} = image.dataset;
  if (coverAsset) {
    let url;
    try {
      url = await mediaObjectUrl(coverAsset);
      if (image.isConnected && await showCoverImage(image, url)) return;
    } catch {} finally {
      releaseMediaUrl(url);
    }
  }
  if (coverSample && (!connected || connected.supportsCovers) && image.isConnected) {
    if (await showCoverImage(image, mediaUrl(coverSample))) return;
  }
  if (coverRendered && image.isConnected) {
    if (await showCoverImage(image,'/api/stream/'+encodeURIComponent(coverRendered)+'/poster.jpg')) return;
  }
  if (coverSlide && image.isConnected) {
    if (await showCoverImage(image, coverSlide)) return;
  }
  if (coverVideo && image.isConnected) {
    let source;
    let result;
    try {
      source = await mediaObjectUrl(videoAsset, coverVideo);
      const blob = await captureVideoFrame(source);
      if (image.isConnected) {
        result = URL.createObjectURL(blob);
        await showCoverImage(image, result);
      }
    } catch {} finally {
      releaseMediaUrl(source);
      releaseMediaUrl(result);
    }
  }
}

let coverObserver;
const startedCoverLoads = new WeakSet();

function refreshCourseCovers() {
  coverObserver?.disconnect();
  const images = [...document.querySelectorAll('img[data-cover-asset]')]
    .filter(image => !startedCoverLoads.has(image));
  if (!images.length) return;
  const load = image => {
    startedCoverLoads.add(image);
    void loadCoverImage(image);
  };
  if (!('IntersectionObserver' in window)) {
    images.forEach(load);
    return;
  }
  // The image stays hidden until it loads, so observe the visible cover frame.
  const frames = new Map(images.map(image => [image.parentElement, image]));
  coverObserver = new IntersectionObserver((entries, observer) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      observer.unobserve(entry.target);
      load(frames.get(entry.target));
    }
  }, {rootMargin: '120px'});
  for (const frame of frames.keys()) coverObserver.observe(frame);
}

function coverSummaryView(draft) {
  let description = '可上传自定义封面';
  if (draft.cover) description = '已设置课程封面';
  else if (draft.chapters.some(chapter => chapter.kind === 'video')) description = '默认使用首个视频的画面';
  else if (draft.chapters.some(chapter => chapter.kind === 'slides')) description = '默认使用首个课件的第一页';
  const unavailable = coverEditorEnabled() ? '' : ' disabled title="重启本地服务后可设置"';
  return `<div class="cover-summary">
    <div class="cover-summary-preview">${courseArt(draft)}</div>
    <div class="grow"><h3>课程封面</h3><p class="footnote">${description}</p></div>
    ${btn('设置封面', 'edit-cover', '', false, unavailable)}
  </div>`;
}

function showCoverEditor(draft) {
  if (!coverEditorEnabled()) return;
  modal('设置课程封面', coverEditorView(draft));
  refreshCourseCovers();
}

function coverEditorView(draft) {
  const videos = draft.chapters.filter(chapter => chapter.kind === 'video');
  return `<div class="cover-editor">
    <div class="cover-editor-preview">${courseArt(draft)}</div>
    <div class="cover-editor-controls">
      <p class="footnote">${coverEditorEnabled()
        ? '默认使用首个视频的画面。可指定章节和时间抽帧，也可上传 JPG、PNG 或 WebP，最大 5 MB。'
        : '重启本地服务后可设置并保存课程封面。'}</p>
      ${coverEditorEnabled() ? `
        ${videos.length ? `<div class="cover-frame-options">
          <label class="field">视频章节<select id="cover-video">${videos.map(chapter => opt(chapter.id, '', chapter.title)).join('')}</select></label>
          <label class="field">时间（秒）<input id="cover-time" type="number" inputmode="decimal" step="any" placeholder="自动"></label>
          ${btn('从视频抽帧','capture-cover','video')}
        </div>` : ''}
        <div class="actions tabsection">
          <label class="btn cover-upload-button">${ic('plus')}上传封面<input type="file" id="cover-upload" accept=".jpg,.jpeg,.png,.webp"></label>
          ${draft.cover ? btn('恢复默认封面','reset-cover') : ''}
        </div>
        <p id="cover-status" class="footnote" role="status">${draft.cover ? '已选择课程封面，保存课程后生效。' : ''}</p>
      ` : ''}
    </div>
  </div>`;
}

async function saveCoverImage(blob, name = 'course-frame.jpg') {
  const file = blob instanceof File ? blob : new File([blob], name, {type: blob.type});
  if (connected) return (await uploadToService(file)).id;
  const asset = uid();
  await putBlob(asset, file);
  return asset;
}

async function uploadCoverImage(file) {
  if (!file || !coverEditorEnabled()) return;
  await updateCourseCover(async () => {
    if (!/\.(jpe?g|png|webp)$/i.test(file.name) || file.size > 5 * 1024 * 1024) {
      throw Error('请选择 5 MB 以内的 JPG、PNG 或 WebP。');
    }
    const url = URL.createObjectURL(file);
    try {
      const image = new Image();
      image.src = url;
      await image.decode();
      return await saveCoverImage(file);
    } catch (error) {
      if (error instanceof DOMException) throw Error('无法打开所选图片，请换一张封面。');
      throw error;
    } finally {
      URL.revokeObjectURL(url);
    }
  });
}

async function captureCourseCover() {
  const chosen = document.getElementById('cover-video')?.value;
  const chapter = editDraft?.chapters.find(item => item.id === chosen);
  if (!chapter || !coverEditorEnabled()) return;
  const input = document.getElementById('cover-time').value.trim();
  const seconds = input === '' ? null : Number(input);
  await updateCourseCover(async () => {
    if (seconds !== null && (!Number.isFinite(seconds) || seconds < 0)) throw Error('请输入有效的时间（秒）。');
    const source = await mediaObjectUrl(chapter.asset, chapter.src);
    try {
      return await saveCoverImage(await captureVideoFrame(source, seconds));
    } finally {
      releaseMediaUrl(source);
    }
  });
}

async function updateCourseCover(getAsset) {
  if (!editDraft || uploading) return;
  const draft = editDraft;
  const status = document.getElementById('cover-status');
  uploading = true;
  status.textContent = '正在准备封面…';
  try {
    const asset = await getAsset();
    if (editDraft !== draft) return;
    draft.cover = asset;
    render();
    toast('封面已更新，保存课程后生效');
  } catch (error) {
    status.textContent = error.message || '准备封面失败，请重试。';
  } finally {
    uploading = false;
  }
}
