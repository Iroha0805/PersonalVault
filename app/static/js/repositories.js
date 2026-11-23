
/**
 * Personal Vault - 仓库管理页面
 *
 * 依赖：
 * api.js：负责 API 请求
 * dialog.js：负责公共弹窗打开和拖动
 *
 * 职责：
 * 1. 获取和渲染仓库列表
 * 2. 创建仓库
 * 3. 编辑仓库
 * 4. 删除仓库
 * 5. 管理仓库弹窗的业务状态
 */

// 当前用户的仓库列表
let repositories = [];

// 当前正在编辑的仓库 ID
let editingRepositoryId = null;

// 当前准备删除的仓库 ID
let deletingRepositoryId = null;


/**
 * 显示错误信息
 */
function showRepositoryError(error) {

    console.error("仓库操作失败：", error);

    if (error.status === 401) {
        window.location.href = "/login";
        return;
    }

    alert(error.message || "操作失败，请稍后重试");
}


/**
 * 获取页面弹窗元素
 */
function getRepositoryDialogs() {

    return {
        formDialog: document.querySelector("#repository-dialog"),
        deleteDialog: document.querySelector("#delete-repository-dialog"),
        form: document.querySelector("#repository-form"),
        title: document.querySelector("#repository-dialog-title"),
        name: document.querySelector("#repository-name"),
        description: document.querySelector("#repository-description"),
        submitButton: document.querySelector("#repository-submit-button"),
        deleteMessage: document.querySelector("#delete-repository-message"),
        deleteButton: document.querySelector("#confirm-delete-button")
    };
}


/**
 * 打开公共弹窗
 *
 * 具体的弹窗定位和拖动交给 dialog.js 处理。
 */
function showRepositoryDialog(dialog) {

    if (typeof window.showAppDialog !== "function") {
        console.error("公共弹窗脚本 dialog.js 尚未加载");
        return;
    }

    window.showAppDialog(dialog);
}


/**
 * 获取仓库列表
 */
async function loadRepositories() {

    const listElement = document.querySelector(".repositories-list");

    if (!listElement) {
        console.error("找不到 .repositories-list 元素");
        return;
    }

    listElement.textContent = "正在加载仓库...";

    try {

        const result = await apiRequest("/api/repositories");

        if (!Array.isArray(result.data)) {
            throw new Error("服务器返回的仓库数据格式错误");
        }

        repositories = result.data;

        renderRepositories();

    } catch (error) {

        listElement.textContent = "仓库加载失败";
        updateRepositoryStatistics();
        showRepositoryError(error);
    }
}


/**
 * 创建单个仓库 DOM 元素
 */
function createRepositoryElement(repository) {

    const item = document.createElement("div");
    item.className = "repository-item";
    item.dataset.repositoryId = repository.id;

    // 仓库基本信息
    const info = document.createElement("div");
    info.className = "repository-info";

    const name = document.createElement("h3");

    const nameLink = document.createElement("a");
    nameLink.className = "repository-name-link";
    nameLink.textContent = repository.name;
    nameLink.href = `/repositories/${encodeURIComponent(repository.id)}`;

    name.appendChild(nameLink);

    const description = document.createElement("p");
    description.textContent =
        repository.description || "暂无仓库描述";

    info.append(name, description);

    // 仓库附加信息
    const meta = document.createElement("div");
    meta.className = "repository-meta";

    const status = document.createElement("span");
    status.className = "repository-visibility";
    status.textContent = repository.status;

    const createdAt = document.createElement("span");
    createdAt.className = "repository-created-at";

    createdAt.textContent = repository.created_at
        ? `创建时间：${new Date(repository.created_at).toLocaleDateString()}`
        : "";

    meta.append(status, createdAt);

    // 操作按钮
    const actions = document.createElement("div");
    actions.className = "repository-actions";

    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.textContent = "编辑";
    editButton.className = "edit-repository-button";
    editButton.dataset.action = "edit";

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.textContent = "删除";
    deleteButton.className = "delete-repository-button";
    deleteButton.dataset.action = "delete";

    actions.append(editButton, deleteButton);

    item.append(info, meta, actions);

    return item;
}


/**
 * 更新仓库统计信息
 */
function updateRepositoryStatistics() {

    const totalElement = document.querySelector("#repository-total");
    const countElement = document.querySelector("#repository-list-count");

    if (totalElement) {
        totalElement.textContent = repositories.length;
    }

    if (countElement) {
        countElement.textContent = `共 ${repositories.length} 个仓库`;
    }
}


/**
 * 渲染仓库列表
 */
function renderRepositories() {

    const listElement = document.querySelector(".repositories-list");

    if (!listElement) {
        return;
    }

    listElement.replaceChildren();

    updateRepositoryStatistics();

    if (repositories.length === 0) {

        const emptyMessage = document.createElement("p");
        emptyMessage.className = "repositories-empty";
        emptyMessage.textContent =
            "还没有仓库，点击上方按钮创建一个吧。";

        listElement.appendChild(emptyMessage);

        return;
    }

    const fragment = document.createDocumentFragment();

    repositories.forEach(repository => {
        fragment.appendChild(
            createRepositoryElement(repository)
        );
    });

    listElement.appendChild(fragment);
}


/**
 * 打开创建仓库弹窗
 */
function openCreateDialog() {

    const dialogs = getRepositoryDialogs();

    editingRepositoryId = null;

    dialogs.form.reset();

    dialogs.title.textContent = "创建仓库";
    dialogs.submitButton.textContent = "创建";

    showRepositoryDialog(dialogs.formDialog);

    dialogs.name.focus();
}


/**
 * 打开编辑仓库弹窗
 */
function openEditDialog(repositoryId) {

    const repository = repositories.find(
        item => String(item.id) === String(repositoryId)
    );

    if (!repository) {
        alert("找不到该仓库");
        return;
    }

    const dialogs = getRepositoryDialogs();

    editingRepositoryId = repository.id;

    dialogs.name.value = repository.name;
    dialogs.description.value = repository.description || "";

    dialogs.title.textContent = "编辑仓库";
    dialogs.submitButton.textContent = "保存修改";

    showRepositoryDialog(dialogs.formDialog);

    dialogs.name.focus();
}


/**
 * 提交创建 / 编辑表单
 */
async function submitRepositoryForm(event) {

    event.preventDefault();

    const dialogs = getRepositoryDialogs();

    const name = dialogs.name.value.trim();
    const description = dialogs.description.value.trim();

    if (!name) {
        alert("仓库名称不能为空");
        dialogs.name.focus();
        return;
    }

    dialogs.submitButton.disabled = true;

    try {

        if (editingRepositoryId === null) {

            await apiRequest("/api/repositories", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    name,
                    description
                })
            });

        } else {

            await apiRequest(
                `/api/repositories/${encodeURIComponent(editingRepositoryId)}`,
                {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        name,
                        description
                    })
                }
            );
        }

        dialogs.formDialog.close();

        editingRepositoryId = null;

        await loadRepositories();

        alert("操作成功");

    } catch (error) {

        showRepositoryError(error);

    } finally {

        dialogs.submitButton.disabled = false;
    }
}


/**
 * 打开删除确认弹窗
 */
function openDeleteDialog(repositoryId) {

    const repository = repositories.find(
        item => String(item.id) === String(repositoryId)
    );

    if (!repository) {
        alert("找不到该仓库");
        return;
    }

    const dialogs = getRepositoryDialogs();

    deletingRepositoryId = repository.id;

    dialogs.deleteMessage.textContent =
        `确定删除仓库「${repository.name}」吗？`;

    showRepositoryDialog(dialogs.deleteDialog);
}


/**
 * 确认删除仓库
 */
async function confirmDeleteRepository() {

    if (deletingRepositoryId === null) {
        return;
    }

    const dialogs = getRepositoryDialogs();

    dialogs.deleteButton.disabled = true;

    try {

        await apiRequest(
            `/api/repositories/${encodeURIComponent(deletingRepositoryId)}`,
            {
                method: "DELETE"
            }
        );

        dialogs.deleteDialog.close();

        deletingRepositoryId = null;

        await loadRepositories();

        alert("仓库删除成功");

    } catch (error) {

        showRepositoryError(error);

    } finally {

        dialogs.deleteButton.disabled = false;
    }
}


/**
 * 关闭弹窗按钮
 */
function bindDialogCloseButtons() {

    document.querySelectorAll("[data-close-dialog]").forEach(button => {

        button.addEventListener("click", () => {

            const dialog = button.closest("dialog");

            if (dialog) {
                dialog.close();
            }

            if (dialog?.id === "repository-dialog") {
                editingRepositoryId = null;
            }

            if (dialog?.id === "delete-repository-dialog") {
                deletingRepositoryId = null;
            }
        });
    });
}


/**
 * 页面初始化
 */
document.addEventListener("DOMContentLoaded", () => {

    // 1. 绑定创建仓库按钮
    const createButton = document.querySelector(
        ".create-repository-button"
    );

    if (createButton) {
        createButton.addEventListener("click", openCreateDialog);
    }

    // 2. 绑定创建 / 编辑表单提交
    const dialogs = getRepositoryDialogs();

    if (dialogs.form) {
        dialogs.form.addEventListener("submit", submitRepositoryForm);
    }

    // 3. 绑定删除确认按钮
    if (dialogs.deleteButton) {
        dialogs.deleteButton.addEventListener(
            "click",
            confirmDeleteRepository
        );
    }

    // 4. 绑定弹窗关闭按钮
    bindDialogCloseButtons();

    // 5. 仓库列表事件委托
    const listElement = document.querySelector(".repositories-list");

    if (listElement) {

        listElement.addEventListener("click", event => {

            const button = event.target.closest("button[data-action]");

            if (!button) {
                return;
            }

            const item = button.closest(".repository-item");

            if (!item) {
                return;
            }

            const repositoryId = item.dataset.repositoryId;
            const action = button.dataset.action;

            if (action === "edit") {
                openEditDialog(repositoryId);
            }

            if (action === "delete") {
                openDeleteDialog(repositoryId);
            }
        });
    }

    // 6. 页面加载时获取仓库
    loadRepositories();
});
