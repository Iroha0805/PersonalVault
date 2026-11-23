
// =========================
// 当前网页的 Access Token 状态
// =========================

// Access Token 只保存在当前页面内存中
// 不写入 localStorage 或 sessionStorage
let accessToken = null;

// Access Token 的过期时间（毫秒时间戳）
let tokenExpiresAt = 0;

// 正在进行的令牌获取请求
// 避免多个 API 请求同时触发多个令牌获取请求
let tokenRequestPromise = null;


// =========================
// API 错误类型
// =========================

class ApiError extends Error {

    constructor(message, status, data = null) {

        super(message);

        this.name = "ApiError";
        this.status = status;
        this.data = data;
    }
}


// =========================
// 获取 Access Token
// =========================

async function getAccessToken(forceRefresh = false) {

    // ① 如果令牌仍然有效，并且没有强制刷新，直接复用
    // 提前 30 秒刷新，避免请求过程中令牌刚好过期
    if (
        !forceRefresh &&
        accessToken &&
        Date.now() < tokenExpiresAt - 30_000
    ) {
        return accessToken;
    }

    // ② 如果已经有令牌获取请求正在执行，复用它
    if (tokenRequestPromise) {
        return tokenRequestPromise;
    }

    // ③ 请求服务器获取新的 Access Token
    tokenRequestPromise = (async () => {

        const response = await fetch("/api/auth/web-token", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json"
            }
        });

        // ④ 只读取一次响应文本，再尝试解析 JSON
        const responseText = await response.text();

        let result = null;

        try {
            result = responseText
                ? JSON.parse(responseText)
                : null;
        } catch {

            console.error("获取 Access Token 时服务器返回了非 JSON 数据：", {
                status: response.status,
                statusText: response.statusText,
                contentType: response.headers.get("Content-Type"),
                responseText
            });

            accessToken = null;
            tokenExpiresAt = 0;

            throw new ApiError(
                `获取访问令牌失败：服务器响应格式错误（HTTP ${response.status}）`,
                response.status
            );
        }

        // ⑤ 获取失败，清空本地令牌状态并抛出错误
        if (!response.ok) {

            accessToken = null;
            tokenExpiresAt = 0;

            throw new ApiError(
                result?.message || "获取访问令牌失败",
                response.status,
                result
            );
        }

        // ⑥ 保存新的 Access Token
        accessToken = result?.data?.access_token;

        if (!accessToken) {
            accessToken = null;
            tokenExpiresAt = 0;

            throw new ApiError(
                "服务器未返回有效的访问令牌",
                response.status,
                result
            );
        }

        // 根据服务器返回的有效秒数计算过期时间
        tokenExpiresAt =
            Date.now() + result.data.expires_in * 1000;

        return accessToken;

    })();

    try {

        return await tokenRequestPromise;

    } finally {

        // 请求结束后释放 Promise
        tokenRequestPromise = null;
    }
}


// =========================
// 通用 API 请求
// =========================

async function apiRequest(url, options = {}) {

    // ① 获取当前有效的 Access Token
    let token = await getAccessToken();

    // ② 定义发送请求的方法
    const sendRequest = (currentToken) => {

        const headers = new Headers(options.headers || {});

        headers.set(
            "Authorization",
            `Bearer ${currentToken}`
        );

        return fetch(url, {
            ...options,
            headers,
            credentials: "same-origin"
        });
    };

    // ③ 发送第一次请求
    let response = await sendRequest(token);

    // ④ 如果 Access Token 无效，刷新后重试一次
    if (response.status === 401) {

        token = await getAccessToken(true);

        response = await sendRequest(token);
    }

    // ⑤ 只读取一次响应文本，再尝试解析 JSON
    let result = null;

    if (response.status !== 204) {

        const responseText = await response.text();

        try {

            result = responseText
                ? JSON.parse(responseText)
                : null;

        } catch {

            console.error("服务器响应不是 JSON：", {
                url,
                status: response.status,
                statusText: response.statusText,
                contentType: response.headers.get("Content-Type"),
                responseText
            });

            throw new ApiError(
                `服务器返回的数据格式错误（HTTP ${response.status}）`,
                response.status
            );
        }
    }

    // ⑥ 处理 HTTP 错误
    if (!response.ok) {

        throw new ApiError(
            result?.message || "API 请求失败",
            response.status,
            result
        );
    }

    return result;
}


// =========================
// 文件下载
// =========================

async function apiDownload(url, options = {}) {

    // ① 获取当前有效的 Access Token
    let token = await getAccessToken();

    // ② 定义下载请求
    const sendRequest = (currentToken) => {

        const headers = new Headers(options.headers || {});

        headers.set(
            "Authorization",
            `Bearer ${currentToken}`
        );

        return fetch(url, {
            ...options,
            headers,
            credentials: "same-origin"
        });
    };

    // ③ 发送第一次下载请求
    let response = await sendRequest(token);

    // ④ Access Token 失效时刷新并重试一次
    if (response.status === 401) {

        token = await getAccessToken(true);

        response = await sendRequest(token);
    }

    // ⑤ 下载失败时，读取一次响应文本并尝试解析 JSON
    if (!response.ok) {

        const responseText = await response.text();

        let result = null;

        try {

            result = responseText
                ? JSON.parse(responseText)
                : null;

        } catch {

            console.error("文件下载失败，服务器返回了非 JSON 数据：", {
                url,
                status: response.status,
                statusText: response.statusText,
                contentType: response.headers.get("Content-Type"),
                responseText
            });
        }

        throw new ApiError(
            result?.message || "文件下载失败",
            response.status,
            result
        );
    }

    // ⑥ 将响应主体读取为二进制 Blob
    const blob = await response.blob();

    // ⑦ 从 Content-Disposition 获取服务器提供的文件名
    const disposition =
        response.headers.get("Content-Disposition") || "";

    let filename = "download";

    // 优先读取 filename*=UTF-8''... 格式
    const encodedFilename = disposition.match(
        /filename\*\s*=\s*UTF-8''([^;]+)/i
    );

    if (encodedFilename) {

        try {

            filename = decodeURIComponent(
                encodedFilename[1].trim()
            );

        } catch {

            filename = "download";
        }

    } else {

        // 如果服务器没有提供 UTF-8 文件名，则读取普通 filename
        const normalFilename = disposition.match(
            /filename\s*=\s*"?([^";]+)"?/i
        );

        if (normalFilename) {
            filename = normalFilename[1].trim();
        }
    }

    // ⑧ 创建临时对象 URL
    // Blob URL 让浏览器能够把内存中的二进制数据当作文件下载
    const objectUrl = URL.createObjectURL(blob);

    // ⑨ 创建临时 a 标签触发浏览器下载
    const link = document.createElement("a");

    link.href = objectUrl;
    link.download = filename;

    document.body.appendChild(link);

    link.click();

    // ⑩ 下载触发后移除临时元素
    link.remove();

    // 延迟释放 Blob URL，避免浏览器尚未读取数据就被释放
    setTimeout(() => {
        URL.revokeObjectURL(objectUrl);
    }, 1000);
}
