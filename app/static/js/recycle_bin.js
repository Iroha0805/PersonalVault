
/**
 * Personal Vault - 回收站页面
 *
 * 执行流程：
 * 1. 获取页面元素并初始化状态
 * 2. 请求 /api/auth/web-token 获取 Access Token
 * 3. 携带 Bearer Token 请求回收站 API
 * 4. 根据资源类型渲染列表
 * 5. 处理筛选、恢复和彻底删除
 */

document.addEventListener("DOMContentLoaded", () => {
    // 1. 获取页面元素
    const listElement = document.getElementById("recycle-list");
    const countElement = document.getElementById("recycle-item-count");
    const loadingElement = document.getElementById("recycle-loading");
    const errorElement = document.getElementById("recycle-error");
    const errorMessageElement = document.getElementById("recycle-error-message");
    const emptyElement = document.getElementById("recycle-empty");

    const filterButtons = document.querySelectorAll(
        ".recycle-filter-item[data-resource-type]"
    );

    const emptyBinButton = document.getElementById("empty-bin-button");

    // 2. 初始化筛选状态
    let currentResourceType = "all";

    // 当前尚未实现清空回收站 API，因此禁用按钮
    if (emptyBinButton) {
        emptyBinButton.disabled = true;
        emptyBinButton.title = "清空回收站功能暂未开放";
    }

    /**
     * 3. 获取网页登录状态对应的 Access Token
     *
     * 这里使用 auth 路由的响应格式：
     * { code: 200, data: { access_token: "..." } }
     */
    async function getAccessToken() {
        const response = await fetch("/api/auth/web-token", {
            method: "POST",
            credentials: "same-origin"
        });

        const result = await response.json();

        if (!response.ok || result.code !== 200) {
            throw new Error(
                result.message || "登录状态已失效，请重新登录"
            );
        }

        const accessToken = result.data?.access_token;

        if (!accessToken) {
            throw new Error("获取访问令牌失败");
        }

        return accessToken;
    }

    /**
     * 4. 发送需要身份认证的回收站 API 请求
     *
     * 注意：
     * 回收站路由使用 success 字段，而不是 code 字段。
     */
    async function apiRequest(url, options = {}) {
        const accessToken = await getAccessToken();

        const headers = {
            ...options.headers,
            Authorization: `Bearer ${accessToken}`
        };

        const response = await fetch(url, {
            ...options,
            headers,
            credentials: "same-origin"
        });

        const result = await response.json();

        if (!response.ok || result.success !== true) {
            throw new Error(
                result.message || "请求失败，请稍后重试"
            );
        }

        return result.data;
    }

    /**
     * 5. 显示加载状态
     */
    function showLoading() {
        loadingElement.hidden = false;
        errorElement.hidden = true;
        emptyElement.hidden = true;
        listElement.innerHTML = "";

        if (countElement) {
            countElement.textContent = "";
        }
    }

    /**
     * 6. 显示真正发生的请求错误
     */
    function showError(message) {
        loadingElement.hidden = true;
        emptyElement.hidden = true;
        errorElement.hidden = false;
        errorMessageElement.textContent = message;

        if (countElement) {
            countElement.textContent = "";
        }
    }

    /**
     * 7. 格式化删除时间
     */
    function formatDeletedAt(value) {
        if (!value) {
            return "删除时间未知";
        }

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return "删除时间未知";
        }

        return `删除时间：${date.toLocaleString("zh-CN")}`;
    }

    /**
     * 8. 获取资源类型对应的中文名称
     */
    function getResourceTypeName(type) {
        const names = {
            file: "文件",
            article: "仓库文章",
            post: "资源中心文章"
        };

        return names[type] || "未知资源";
    }

    /**
     * 9. 创建回收站资源节点
     *
     * 外部数据统一使用 textContent 插入，
     * 避免资源名称等内容被当作 HTML 执行。
     */
    function createRecycleItem(item) {
        const container = document.createElement("div");
        container.className = "recycle-item";
        container.dataset.recycleBinId = String(item.recycle_bin_id);

        const info = document.createElement("div");
        info.className = "recycle-item-info";

        const name = document.createElement("div");
        name.className = "recycle-item-name";
        name.textContent = item.name || "未命名资源";

        const meta = document.createElement("div");
        meta.className = "recycle-meta";

        const type = document.createElement("span");
        type.className = "recycle-resource-type";
        type.textContent = getResourceTypeName(item.resource_type);

        const deletedAt = document.createElement("span");
        deletedAt.className = "recycle-deleted-time";
        deletedAt.textContent = formatDeletedAt(item.deleted_at);

        meta.append(type, deletedAt);
        info.append(name, meta);

        const actions = document.createElement("div");
        actions.className = "recycle-item-actions";

        const restoreButton = document.createElement("button");
        restoreButton.type = "button";
        restoreButton.className = "restore-button";
        restoreButton.dataset.action = "restore";
        restoreButton.textContent = "恢复";

        const deleteButton = document.createElement("button");
        deleteButton.type = "button";
        deleteButton.className = "delete-button";
        deleteButton.dataset.action = "delete";
        deleteButton.textContent = "彻底删除";

        actions.append(restoreButton, deleteButton);
        container.append(info, actions);

        return container;
    }

    /**
     * 10. 渲染回收站列表
     */
    function renderRecycleItems(items) {
        listElement.innerHTML = "";

        if (countElement) {
            countElement.textContent = `共 ${items.length} 项`;
        }

        if (items.length === 0) {
            emptyElement.hidden = false;
            return;
        }

        emptyElement.hidden = true;

        const fragment = document.createDocumentFragment();

        items.forEach(item => {
            fragment.appendChild(createRecycleItem(item));
        });

        listElement.appendChild(fragment);
    }

    /**
     * 11. 获取当前筛选条件下的回收站资源
     */
    async function loadRecycleItems() {
        showLoading();

        try {
            const query = new URLSearchParams({
                resource_type: currentResourceType
            });

            const data = await apiRequest(
                `/api/recycle-bin?${query.toString()}`
            );

            if (!Array.isArray(data)) {
                throw new Error("回收站数据格式错误");
            }

            loadingElement.hidden = true;
            errorElement.hidden = true;

            renderRecycleItems(data);

        } catch (error) {
            showError(error.message);
        }
    }

    /**
     * 12. 处理资源类型筛选
     *
     * 新分类：
     * all        全部
     * repository 仓库资源（文件、图片、视频、仓库文章）
     * post       资源中心文章
     */
    filterButtons.forEach(button => {
        button.addEventListener("click", () => {
            currentResourceType = button.dataset.resourceType;

            filterButtons.forEach(item => {
                const isActive = item === button;

                item.classList.toggle("active", isActive);
                item.setAttribute("aria-pressed", String(isActive));
            });

            loadRecycleItems();
        });
    });

    /**
     * 13. 处理恢复和彻底删除
     *
     * 使用事件委托，避免给每个资源按钮单独绑定事件。
     */
    listElement.addEventListener("click", async event => {
        const button = event.target.closest("button[data-action]");

        if (!button) {
            return;
        }

        const itemElement = button.closest(".recycle-item");

        if (!itemElement) {
            return;
        }

        const recycleBinId = itemElement.dataset.recycleBinId;
        const action = button.dataset.action;

        if (!recycleBinId) {
            return;
        }

        // 彻底删除前先确认，避免误操作
        if (action === "delete") {
            const confirmed = window.confirm(
                "彻底删除后将无法恢复，确定要删除这项资源吗？"
            );

            if (!confirmed) {
                return;
            }
        }

        // 防止重复点击
        const actionButtons = itemElement.querySelectorAll("button");

        actionButtons.forEach(item => {
            item.disabled = true;
        });

        try {
            if (action === "restore") {
                await apiRequest(
                    `/api/recycle-bin/${encodeURIComponent(recycleBinId)}/restore`,
                    { method: "POST" }
                );

            } else if (action === "delete") {
                await apiRequest(
                    `/api/recycle-bin/${encodeURIComponent(recycleBinId)}`,
                    { method: "DELETE" }
                );

            } else {
                actionButtons.forEach(item => {
                    item.disabled = false;
                });
                return;
            }

            // 操作成功后刷新当前筛选条件
            await loadRecycleItems();

        } catch (error) {
            window.alert(error.message);

            actionButtons.forEach(item => {
                item.disabled = false;
            });
        }
    });

    /**
     * 14. 页面初始化：默认加载全部回收站资源
     */
    loadRecycleItems();
});
