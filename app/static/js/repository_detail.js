
// =========================
// 当前页面状态
// =========================

const detailContainer = document.getElementById("repository-detail");

const repositoryId = Number(detailContainer.dataset.repositoryId);

const folderId = detailContainer.dataset.folderId
    ? Number(detailContainer.dataset.folderId)
    : null;

let resources = [];
let editingFolderId = null;
let deletingFolderId = null;

let resourceRequestId = 0;

// 预览状态
let previewObjectUrl = null;
let previewRequestId = 0;

// 第三方预览库加载状态，避免重复加载
const externalScriptPromises = new Map();


// =========================
// 获取页面元素
// =========================

const folderList = document.getElementById("folder-list");
const folderLoading = document.getElementById("folder-loading");
const folderEmpty = document.getElementById("folder-empty");
const folderError = document.getElementById("folder-error");
const folderErrorMessage = document.getElementById("folder-error-message");
const folderCount = document.getElementById("folder-count");

const resourceSearchForm = document.getElementById("resource-search-form");
const resourceSearchInput = document.getElementById("resource-search-input");
const resourceTypeFilter = document.getElementById("resource-type-filter");
const resourceSearchClearButton = document.getElementById(
    "resource-search-clear-button"
);
const resourceListTitle = document.getElementById("resource-list-title");

const uploadFileButton = document.getElementById("upload-file-button");
const uploadFileInput = document.getElementById("upload-file-input");

const folderEmptyTitle = document.getElementById("folder-empty-title");
const folderEmptyDescription = document.getElementById(
    "folder-empty-description"
);

const folderDialog = document.getElementById("folder-dialog");
const folderForm = document.getElementById("folder-form");
const folderDialogTitle = document.getElementById("folder-dialog-title");
const folderNameInput = document.getElementById("folder-name");
const folderSubmitButton = document.getElementById("folder-submit-button");

const deleteFolderDialog = document.getElementById("delete-folder-dialog");
const deleteFolderMessage = document.getElementById("delete-folder-message");
const confirmDeleteButton = document.getElementById(
    "confirm-delete-folder-button"
);

// 资源预览弹窗
const filePreviewDialog = document.getElementById("file-preview-dialog");
const filePreviewTitle = document.getElementById("file-preview-title");
const filePreviewContainer = document.getElementById(
    "file-preview-container"
);
const closeFilePreviewButton = document.getElementById(
    "close-file-preview-button"
);


// =========================
// 资源类型配置
// =========================

const RESOURCE_TYPES = {
    folder: {
        label: "文件夹",
        icon: "📁"
    },
    file: {
        label: "文件",
        icon: "📄"
    },
    image: {
        label: "图片",
        icon: "🖼️"
    },
    video: {
        label: "视频",
        icon: "🎬"
    },
    article: {
        label: "文章",
        icon: "📝"
    }
};


// =========================
// 获取文件的预览类型
// =========================

function getFilePreviewType(resource) {

    const mimeType = (resource.mime_type || "").toLowerCase();
    const fileName = (resource.name || "").toLowerCase();

    // 图片
    if (
        mimeType.startsWith("image/") ||
        /\.(jpg|jpeg|png|gif|webp|avif|bmp)$/.test(fileName)
    ) {
        return "image";
    }

    // 视频
    if (
        mimeType.startsWith("video/") ||
        /\.(mp4|webm|ogv|ogg)$/.test(fileName)
    ) {
        return "video";
    }

    // PDF
    if (
        mimeType === "application/pdf" ||
        fileName.endsWith(".pdf")
    ) {
        return "pdf";
    }

    // Word 新版 DOCX
    if (
        mimeType ===
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document" ||
        fileName.endsWith(".docx")
    ) {
        return "docx";
    }

    return null;
}


// =========================
// 获取资源实际显示类型
// =========================

function getResourceDisplayType(resource) {

    if (resource.type !== "file") {
        return resource.type;
    }

    const previewType = getFilePreviewType(resource);

    if (previewType === "image") {
        return "image";
    }

    if (previewType === "video") {
        return "video";
    }

    return "file";
}


// =========================
// 判断当前是否处于搜索模式
// =========================

function isSearchMode() {

    const searchTerm = resourceSearchInput.value.trim();
    const resourceType = resourceTypeFilter.value;

    return Boolean(searchTerm) || resourceType !== "all";
}


// =========================
// 加载统一资源列表
// =========================

async function loadResources() {

    const currentRequestId = ++resourceRequestId;

    const searchTerm = resourceSearchInput.value.trim();
    const resourceType = resourceTypeFilter.value;

    const searching = Boolean(searchTerm) || resourceType !== "all";

    resourceListTitle.textContent = searching
        ? "搜索结果"
        : folderId !== null
            ? "当前文件夹"
            : "仓库根目录";

    folderLoading.hidden = false;
    folderEmpty.hidden = true;
    folderError.hidden = true;
    folderList.innerHTML = "";

    try {

        // 构建查询参数
        const params = new URLSearchParams();

        // 参数名称必须与后端 get_repository_resources_api 一致
        if (searchTerm) {
            params.set("search_term", searchTerm);
        }

        if (resourceType !== "all") {
            params.set("resource_type", resourceType);
        }

        // 后端使用 folder_id，而不是 parent_id
        if (folderId !== null) {
            params.set("folder_id", folderId);
        }

        const queryString = params.toString();

        let url = `/api/repositories/${repositoryId}/resources`;

        if (queryString) {
            url += `?${queryString}`;
        }

        // 请求当前仓库资源
        const result = await apiRequest(url);

        // 丢弃已经过时的请求结果
        if (currentRequestId !== resourceRequestId) {
            return false;
        }

        if (!result || !Array.isArray(result.data)) {
            throw new Error("服务器返回的资源数据格式错误");
        }

        resources = result.data;

        renderResources();

        // 统计资源数量
        const counts = {
            folder: 0,
            file: 0,
            image: 0,
            video: 0,
            article: 0
        };

        resources.forEach(resource => {

            const displayType = getResourceDisplayType(resource);

            if (Object.hasOwn(counts, displayType)) {
                counts[displayType]++;
            }
        });

        folderCount.textContent =
            `${counts.folder} 个文件夹 · ` +
            `${counts.article} 篇文章 · ` +
            `${counts.image} 张图片 · ` +
            `${counts.video} 个视频 · ` +
            `${counts.file} 个其他文件`;

        return true;

    } catch (error) {

        if (currentRequestId !== resourceRequestId) {
            return false;
        }

        console.error("加载资源失败：", error);

        folderErrorMessage.textContent =
            error.message || "资源加载失败，请稍后重试";

        folderError.hidden = false;
        folderCount.textContent = "加载失败";

        return false;

    } finally {

        if (currentRequestId === resourceRequestId) {
            folderLoading.hidden = true;
        }
    }
}


// =========================
// 创建资源 DOM 元素
// =========================

function createResourceElement(resource) {

    const displayType = getResourceDisplayType(resource);
    const config = RESOURCE_TYPES[displayType];

    if (!config) {
        return null;
    }

    const item = document.createElement("div");
    item.className = "folder-item";
    item.dataset.resourceType = displayType;

    // 创建资源图标
    const icon = document.createElement("div");
    icon.className = "folder-icon";
    icon.textContent = config.icon;

    // 创建资源信息区域
    const info = document.createElement("div");
    info.className = "folder-info";

    const isFolder = resource.type === "folder";
    const isFile = resource.type === "file";

    const isPreviewable =
        isFile && getFilePreviewType(resource) !== null;

    // 文件夹、文件和媒体资源使用按钮
    const nameElement = document.createElement(
        isFolder || isFile ? "button" : "span"
    );

    if (isFolder) {

        nameElement.type = "button";
        nameElement.className = "folder-name";
        nameElement.dataset.action = "enter";
        nameElement.dataset.id = resource.id;

    } else if (isFile) {

        nameElement.type = "button";
        nameElement.className = "folder-name resource-name";

        // 支持预览的文件进入预览，不支持的文件继续下载
        nameElement.dataset.action = isPreviewable
            ? "preview"
            : "download";

        nameElement.dataset.id = resource.id;

    } else {

        nameElement.className = "folder-name resource-name";
    }

    nameElement.textContent = resource.name;

    // 创建资源说明
    const meta = document.createElement("div");
    meta.className = "folder-meta";

    const createdAt = resource.created_at
        ? new Date(resource.created_at).toLocaleDateString()
        : "未知";

    if (isFile) {

        const size = Number(resource.file_size || 0);

        meta.textContent =
            `${config.label} · ${formatFileSize(size)} · 创建于 ${createdAt}`;

    } else {

        meta.textContent = `${config.label} · 创建于 ${createdAt}`;
    }

    info.append(nameElement, meta);

    // 创建操作区域
    const actions = document.createElement("div");
    actions.className = "folder-actions";

    // 文件夹支持重命名和删除
    if (isFolder) {

        const editButton = document.createElement("button");
        editButton.type = "button";
        editButton.textContent = "重命名";
        editButton.dataset.action = "edit";
        editButton.dataset.id = resource.id;

        const deleteButton = document.createElement("button");
        deleteButton.type = "button";
        deleteButton.textContent = "删除";
        deleteButton.className = "folder-delete-button";
        deleteButton.dataset.action = "delete";
        deleteButton.dataset.id = resource.id;

        actions.append(editButton, deleteButton);
    }

    // 文件、图片、视频增加删除入口
    // 后端已有 DELETE /api/files/<file_id> 接口
    if (isFile) {

        const deleteButton = document.createElement("button");
        deleteButton.type = "button";
        deleteButton.textContent = "删除";
        deleteButton.className = "folder-delete-button";
        deleteButton.dataset.action = "delete-file";
        deleteButton.dataset.id = resource.id;

        actions.appendChild(deleteButton);
    }

    item.append(icon, info, actions);

    return item;
}


// =========================
// 文件大小格式化
// =========================

function formatFileSize(size) {

    if (size < 1024) {
        return `${size} B`;
    }

    if (size < 1024 ** 2) {
        return `${(size / 1024).toFixed(1)} KB`;
    }

    if (size < 1024 ** 3) {
        return `${(size / 1024 ** 2).toFixed(1)} MB`;
    }

    return `${(size / 1024 ** 3).toFixed(1)} GB`;
}


// =========================
// 渲染统一资源列表
// =========================

function renderResources() {

    folderList.innerHTML = "";

    const searching = isSearchMode();

    if (resources.length === 0) {

        folderEmpty.hidden = false;

        if (searching) {

            folderEmptyTitle.textContent = "没有找到匹配的资源";

            folderEmptyDescription.textContent =
                "尝试修改搜索关键词或切换资源类型。";

            document.getElementById(
                "empty-create-folder-button"
            ).hidden = true;

        } else {

            folderEmptyTitle.textContent = "这个目录还是空的";

            folderEmptyDescription.textContent =
                "创建文件夹，开始整理你的个人资料。";

            document.getElementById(
                "empty-create-folder-button"
            ).hidden = false;
        }

        return;
    }

    folderEmpty.hidden = true;

    const fragment = document.createDocumentFragment();

    resources.forEach(resource => {

        const element = createResourceElement(resource);

        if (element) {
            fragment.appendChild(element);
        }
    });

    folderList.appendChild(fragment);
}


// =========================
// 搜索资源
// =========================

async function searchResources(event) {

    event.preventDefault();

    await loadResources();
}


// =========================
// 清空搜索条件
// =========================

async function clearResourceSearch() {

    resourceSearchInput.value = "";
    resourceTypeFilter.value = "all";

    await loadResources();
}


// =========================
// 文件上传
// =========================

async function uploadFile(file) {

    const formData = new FormData();

    formData.append("file", file);

    if (folderId !== null) {
        formData.append("folder_id", String(folderId));
    }

    return await apiRequest(
        `/api/repositories/${repositoryId}/files`,
        {
            method: "POST",
            body: formData
        }
    );
}


// =========================
// 处理文件选择和上传
// =========================

async function handleFileUpload() {

    const file = uploadFileInput.files[0];

    if (!file) {
        return;
    }

    uploadFileButton.disabled = true;
    uploadFileButton.textContent = "正在上传...";

    try {

        const result = await uploadFile(file);

        const refreshed = await loadResources();

        if (!refreshed) {
            alert("文件上传成功，但资源列表刷新失败，请重新加载页面查看");
            return;
        }

        alert(result.message || "文件上传成功");

    } catch (error) {

        console.error("文件上传失败：", error);

        alert(error.message || "文件上传失败，请稍后重试");

    } finally {

        uploadFileButton.disabled = false;
        uploadFileButton.innerHTML = "<span>↑</span> 上传文件";

        uploadFileInput.value = "";
    }
}


// =========================
// 下载文件
// =========================

async function downloadFile(fileId, button) {

    // 防止用户连续点击同一个下载按钮
    if (button.disabled) {
        return;
    }

    button.disabled = true;

    try {

        await apiDownload(`/api/files/${fileId}/download`);

    } catch (error) {

        console.error("文件下载失败：", error);

        alert(error.message || "文件下载失败，请稍后重试");

    } finally {

        button.disabled = false;
    }
}


// =========================
// 删除文件
// =========================

async function deleteFile(fileId, button) {

    if (button.disabled) {
        return;
    }

    const resource = resources.find(
        item => item.type === "file" &&
            String(item.id) === String(fileId)
    );

    if (!resource) {
        alert("找不到对应的文件信息");
        return;
    }

    // 删除操作会将文件移入回收站，而不是立即物理删除
    const confirmed = window.confirm(
        `确定将文件「${resource.name}」移入回收站吗？`
    );

    if (!confirmed) {
        return;
    }

    button.disabled = true;

    try {

        await apiRequest(`/api/files/${fileId}`, {
            method: "DELETE"
        });

        const refreshed = await loadResources();

        if (!refreshed) {
            alert("文件已移入回收站，但资源列表刷新失败，请重新加载页面");
            return;
        }

    } catch (error) {

        console.error("删除文件失败：", error);

        alert(error.message || "删除文件失败，请稍后重试");

    } finally {

        button.disabled = false;
    }
}


// =========================
// 加载第三方 JavaScript 库
// =========================

function loadExternalScript(src, globalName) {

    // 如果库已经加载，直接返回
    if (window[globalName]) {
        return Promise.resolve(window[globalName]);
    }

    // 如果此前已经开始加载，复用同一个 Promise
    if (externalScriptPromises.has(src)) {
        return externalScriptPromises.get(src);
    }

    const promise = new Promise((resolve, reject) => {

        const script = document.createElement("script");

        script.src = src;
        script.async = true;

        script.onload = () => {

            if (!window[globalName]) {
                reject(
                    new Error(`第三方库加载完成，但没有找到 ${globalName}`)
                );
                return;
            }

            resolve(window[globalName]);
        };

        script.onerror = () => {
            reject(new Error(`第三方库加载失败：${globalName}`));
        };

        document.head.appendChild(script);
    });

    externalScriptPromises.set(src, promise);

    promise.catch(() => {
        externalScriptPromises.delete(src);
    });

    return promise;
}


// =========================
// 加载 Word 预览所需的库
// =========================

async function loadWordPreviewLibraries() {

    const mammothUrl =
        "https://cdn.jsdelivr.net/npm/mammoth@1.9.0/mammoth.browser.min.js";

    const domPurifyUrl =
        "https://cdn.jsdelivr.net/npm/dompurify@3.2.6/dist/purify.min.js";

    const [mammoth, domPurify] = await Promise.all([
        loadExternalScript(mammothUrl, "mammoth"),
        loadExternalScript(domPurifyUrl, "DOMPurify")
    ]);

    return {
        mammoth,
        domPurify
    };
}


// =========================
// 释放当前预览资源
// =========================

function releasePreviewResource() {

    // 如果当前正在播放视频，先停止媒体加载
    const video = filePreviewContainer.querySelector("video");

    if (video) {
        video.pause();
        video.removeAttribute("src");
        video.load();
    }

    // 释放浏览器创建的临时 Blob URL
    if (previewObjectUrl) {
        URL.revokeObjectURL(previewObjectUrl);
        previewObjectUrl = null;
    }

    // 清空预览区域
    filePreviewContainer.replaceChildren();
}


// =========================
// 创建 PDF 预览元素
// =========================

function createPdfPreview(blob) {

    previewObjectUrl = URL.createObjectURL(blob);

    const iframe = document.createElement("iframe");

    iframe.className = "file-preview-pdf";
    iframe.title = "PDF 文档预览";
    iframe.src = previewObjectUrl;

    iframe.style.width = "100%";
    iframe.style.height = "75vh";
    iframe.style.minHeight = "500px";
    iframe.style.border = "0";
    iframe.style.background = "#ffffff";

    return iframe;
}


// =========================
// 创建 Word 文档预览元素
// =========================

async function createDocxPreview(blob) {

    // ① 加载 Mammoth.js 和 DOMPurify
    const {
        mammoth,
        domPurify
    } = await loadWordPreviewLibraries();

    // ② 将 Blob 转换为 ArrayBuffer（二进制数据缓冲区）
    const arrayBuffer = await blob.arrayBuffer();

    // ③ 将 DOCX 转换为 HTML
    const result = await mammoth.convertToHtml({
        arrayBuffer: arrayBuffer
    });

    // ④ 使用 DOMPurify 清理 HTML，避免直接插入不可信内容
    const safeHtml = domPurify.sanitize(result.value, {
        USE_PROFILES: {
            html: true
        }
    });

    // ⑤ 创建文档预览容器
    const wrapper = document.createElement("div");

    wrapper.className = "file-preview-document";

    wrapper.style.width = "100%";
    wrapper.style.maxHeight = "75vh";
    wrapper.style.minHeight = "300px";
    wrapper.style.overflow = "auto";
    wrapper.style.padding = "28px";
    wrapper.style.background = "#ffffff";
    wrapper.style.color = "#222222";
    wrapper.style.textAlign = "left";
    wrapper.style.lineHeight = "1.7";
    wrapper.style.boxSizing = "border-box";

    // 只插入已经经过 DOMPurify 清理的 HTML
    wrapper.innerHTML = safeHtml;

    // ⑥ 限制文档中的图片尺寸，避免撑破预览区域
    wrapper.querySelectorAll("img").forEach(image => {

        image.style.maxWidth = "100%";
        image.style.height = "auto";
    });

    // ⑦ 限制表格宽度
    wrapper.querySelectorAll("table").forEach(table => {

        table.style.maxWidth = "100%";
        table.style.borderCollapse = "collapse";
    });

    return wrapper;
}


// =========================
// 打开文件预览
// =========================

async function previewFile(fileId, button) {

    if (button.disabled) {
        return;
    }

    const resource = resources.find(
        item => item.type === "file" &&
            String(item.id) === String(fileId)
    );

    if (!resource) {
        alert("找不到对应的文件信息");
        return;
    }

    const previewType = getFilePreviewType(resource);

    if (!previewType) {
        return;
    }

    // 生成本次预览请求编号
    // 用于避免快速切换预览时，旧请求覆盖新内容
    const currentRequestId = ++previewRequestId;

    // 清理上一次预览资源
    releasePreviewResource();

    filePreviewTitle.textContent = resource.name;
    filePreviewContainer.textContent = "正在加载预览...";

    if (!filePreviewDialog.open) {
        filePreviewDialog.showModal();
    }

    button.disabled = true;

    try {

        // ① 获取当前 Access Token
        let token = await getAccessToken();

        // ② 携带 JWT 请求文件预览接口
        const sendRequest = currentToken => {
            return fetch(`/api/files/${fileId}/preview`, {
                method: "GET",
                headers: {
                    "Authorization": `Bearer ${currentToken}`
                },
                credentials: "same-origin"
            });
        };

        let response = await sendRequest(token);

        // ③ Access Token 失效时，刷新后重试一次
        if (response.status === 401) {

            token = await getAccessToken(true);

            response = await sendRequest(token);
        }

        // ④ 处理后端返回的错误
        if (!response.ok) {

            let result = null;

            try {
                result = await response.json();
            } catch {
                // 非 JSON 错误响应不在这里继续解析
            }

            throw new ApiError(
                result?.message || "文件预览失败",
                response.status,
                result
            );
        }

        // ⑤ 将响应内容读取为 Blob
        const blob = await response.blob();

        // 如果已经发起新的预览请求，不再处理旧结果
        if (
            currentRequestId !== previewRequestId ||
            !filePreviewDialog.open
        ) {
            return;
        }

        let previewElement;

        // ⑥ 根据文件类型创建预览内容
        if (previewType === "image") {

            previewObjectUrl = URL.createObjectURL(blob);

            previewElement = document.createElement("img");
            previewElement.className = "file-preview-image";
            previewElement.alt = resource.name;
            previewElement.src = previewObjectUrl;

        } else if (previewType === "video") {

            previewObjectUrl = URL.createObjectURL(blob);

            previewElement = document.createElement("video");
            previewElement.className = "file-preview-video";
            previewElement.controls = true;
            previewElement.preload = "metadata";
            previewElement.src = previewObjectUrl;

        } else if (previewType === "pdf") {

            previewElement = createPdfPreview(blob);

        } else if (previewType === "docx") {

            filePreviewContainer.textContent = "正在解析 Word 文档...";

            previewElement = await createDocxPreview(blob);

            // Word 转换可能耗时，需要再次检查请求是否过期
            if (
                currentRequestId !== previewRequestId ||
                !filePreviewDialog.open
            ) {
                return;
            }
        }

        // ⑦ 将预览元素放入弹窗
        filePreviewContainer.replaceChildren(previewElement);

    } catch (error) {

        // 忽略已经过期的请求错误
        if (currentRequestId !== previewRequestId) {
            return;
        }

        console.error("文件预览失败：", error);

        releasePreviewResource();

        filePreviewContainer.textContent =
            error.message || "文件预览失败，请稍后重试";

    } finally {

        button.disabled = false;
    }
}


// =========================
// 关闭文件预览
// =========================

function closeFilePreview() {

    // 使尚未完成的旧预览请求失效
    previewRequestId++;

    releasePreviewResource();
}


// =========================
// 打开创建文件夹弹窗
// =========================

function openCreateDialog() {

    editingFolderId = null;

    folderDialogTitle.textContent = "新建文件夹";
    folderSubmitButton.textContent = "创建";

    folderForm.reset();

    // 使用项目统一的弹窗管理方法
    window.showAppDialog(folderDialog);

    folderNameInput.focus();
}


// =========================
// 打开修改文件夹弹窗
// =========================

function openEditDialog(folderId) {

    const folder = resources.find(
        item => item.type === "folder" &&
            String(item.id) === String(folderId)
    );

    if (!folder) {
        return;
    }

    editingFolderId = folderId;

    folderDialogTitle.textContent = "重命名文件夹";
    folderSubmitButton.textContent = "保存";
    folderNameInput.value = folder.name;

    // 使用项目统一的弹窗管理方法
    window.showAppDialog(folderDialog);

    folderNameInput.focus();
}


// =========================
// 提交创建 / 修改表单
// =========================

async function submitFolderForm(event) {

    event.preventDefault();

    const name = folderNameInput.value.trim();

    if (!name) {
        alert("文件夹名称不能为空");
        return;
    }

    folderSubmitButton.disabled = true;

    try {

        let url;
        let method;
        let body;

        if (editingFolderId === null) {

            url = `/api/repositories/${repositoryId}/folders`;
            method = "POST";

            body = {
                name: name,
                parent_id: folderId
            };

        } else {

            url = `/api/folders/${editingFolderId}`;
            method = "PATCH";

            body = {
                name: name
            };
        }

        await apiRequest(url, {
            method: method,
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(body)
        });

        folderDialog.close();
        editingFolderId = null;

        const refreshed = await loadResources();

        if (!refreshed) {
            alert("文件夹操作成功，但资源列表刷新失败，请重新加载页面查看");
        }

    } catch (error) {

        console.error("文件夹操作失败：", error);

        alert(error.message || "操作失败，请稍后重试");

    } finally {

        folderSubmitButton.disabled = false;
    }
}


// =========================
// 打开删除确认弹窗
// =========================

function openDeleteDialog(folderId) {

    const folder = resources.find(
        item => item.type === "folder" &&
            String(item.id) === String(folderId)
    );

    if (!folder) {
        return;
    }

    deletingFolderId = folderId;

    deleteFolderMessage.textContent =
        `确定删除文件夹「${folder.name}」吗？`;

    // 使用项目统一的弹窗管理方法
    window.showAppDialog(deleteFolderDialog);
}


// =========================
// 确认删除文件夹
// =========================

async function confirmDeleteFolder() {

    if (deletingFolderId === null) {
        return;
    }

    confirmDeleteButton.disabled = true;

    try {

        await apiRequest(`/api/folders/${deletingFolderId}`, {
            method: "DELETE"
        });

        deleteFolderDialog.close();
        deletingFolderId = null;

        const refreshed = await loadResources();

        if (!refreshed) {
            alert("文件夹已删除，但资源列表刷新失败，请重新加载页面查看");
        }

    } catch (error) {

        console.error("删除文件夹失败：", error);

        if (error.status === 409) {
            alert("该文件夹不为空，请先处理其中的资源或子文件夹");
        } else {
            alert(error.message || "删除失败，请稍后重试");
        }

    } finally {

        confirmDeleteButton.disabled = false;
    }
}


// =========================
// 关闭弹窗
// =========================

function bindDialogCloseButtons() {

    const closeButtons = document.querySelectorAll(
        "[data-close-dialog]"
    );

    closeButtons.forEach(button => {

        button.addEventListener("click", () => {

            const dialog = button.closest("dialog");

            if (dialog) {
                dialog.close();
            }
        });
    });

    folderDialog.addEventListener("close", () => {

        editingFolderId = null;
        folderForm.reset();
    });

    deleteFolderDialog.addEventListener("close", () => {

        deletingFolderId = null;
    });

    // 点击预览弹窗关闭按钮
    closeFilePreviewButton.addEventListener(
        "click",
        () => filePreviewDialog.close()
    );

    // 无论点击关闭按钮还是按 Esc 关闭，都清理预览资源
    filePreviewDialog.addEventListener(
        "close",
        closeFilePreview
    );
}


// =========================
// 绑定页面事件
// =========================

function bindEvents() {

    document
        .getElementById("create-folder-button")
        .addEventListener("click", openCreateDialog);

    document
        .getElementById("empty-create-folder-button")
        .addEventListener("click", openCreateDialog);

    folderForm.addEventListener("submit", submitFolderForm);

    confirmDeleteButton.addEventListener(
        "click",
        confirmDeleteFolder
    );

    resourceSearchForm.addEventListener(
        "submit",
        searchResources
    );

    resourceTypeFilter.addEventListener("change", loadResources);

    resourceSearchClearButton.addEventListener(
        "click",
        clearResourceSearch
    );

    // 文件上传
    uploadFileButton.addEventListener("click", () => {
        uploadFileInput.click();
    });

    uploadFileInput.addEventListener("change", handleFileUpload);

    // 资源列表事件委托
    folderList.addEventListener("click", event => {

        const button = event.target.closest("button[data-action]");

        if (!button) {
            return;
        }

        const action = button.dataset.action;
        const id = Number(button.dataset.id);

        if (!Number.isInteger(id) || id <= 0) {
            return;
        }

        if (action === "enter") {

            window.location.href =
                `/repositories/${repositoryId}/folders/${id}`;

        } else if (action === "edit") {

            openEditDialog(id);

        } else if (action === "delete") {

            openDeleteDialog(id);

        } else if (action === "delete-file") {

            deleteFile(id, button);

        } else if (action === "download") {

            downloadFile(id, button);

        } else if (action === "preview") {

            previewFile(id, button);
        }
    });

    document
        .getElementById("retry-load-folders-button")
        .addEventListener("click", loadResources);

    bindDialogCloseButtons();
}


// =========================
// 页面初始化
// =========================

function initializeRepositoryDetail() {
    bindEvents();
    loadResources();
}

// 页面尚未加载完成，等待 DOMContentLoaded
if (document.readyState === "loading") {
    document.addEventListener(
        "DOMContentLoaded",
        initializeRepositoryDetail,
        { once: true }
    );
} else {
    // 页面已经加载完成，立即初始化
    initializeRepositoryDetail();
}
