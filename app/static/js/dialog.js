/**
 * Personal Vault 公共弹窗管理
 *
 * 统一负责：
 * 1. 打开弹窗前重置位置
 * 2. 为所有 .app-dialog 绑定拖动功能
 * 3. 限制弹窗拖动范围，避免拖出浏览器窗口
 */

(function () {
    "use strict";

    /**
     * 打开公共弹窗
     *
     * 每次打开前重置弹窗位置，
     * 避免上次拖动后再次打开时仍停留在旧位置。
     */
    function showAppDialog(dialog) {
        if (!(dialog instanceof HTMLDialogElement)) {
            console.error("showAppDialog: 参数必须是 dialog 元素");
            return;
        }

        if (dialog.open) {
            return;
        }

        // 清除上次拖动留下的位置
        dialog.style.position = "";
        dialog.style.left = "";
        dialog.style.top = "";
        dialog.style.right = "";
        dialog.style.bottom = "";
        dialog.style.margin = "";

        dialog.showModal();
    }

    /**
     * 为单个弹窗绑定拖动功能
     */
    function bindDialogDragging(dialog) {
        const header = dialog.querySelector(".dialog-header");

        if (!header) {
            return;
        }

        // 防止同一个弹窗重复绑定拖动事件
        if (header.dataset.dragBound === "true") {
            return;
        }

        header.dataset.dragBound = "true";

        let isDragging = false;

        // 鼠标按下时的位置
        let startPointerX = 0;
        let startPointerY = 0;

        // 弹窗开始拖动时的位置
        let startDialogX = 0;
        let startDialogY = 0;

        /**
         * 开始拖动
         */
        header.addEventListener("pointerdown", function (event) {
            // 只响应鼠标左键
            if (event.pointerType === "mouse" && event.button !== 0) {
                return;
            }

            // 点击关闭按钮等交互元素时，不启动拖动
            if (event.target.closest("button, input, textarea, select, a")) {
                return;
            }

            if (!dialog.open) {
                return;
            }

            const rect = dialog.getBoundingClientRect();

            isDragging = true;

            startPointerX = event.clientX;
            startPointerY = event.clientY;

            startDialogX = rect.left;
            startDialogY = rect.top;

            // 将弹窗从居中布局切换为可拖动的固定定位
            dialog.style.position = "fixed";
            dialog.style.margin = "0";
            dialog.style.left = `${rect.left}px`;
            dialog.style.top = `${rect.top}px`;
            dialog.style.right = "auto";
            dialog.style.bottom = "auto";

            header.setPointerCapture(event.pointerId);

            event.preventDefault();
        });

        /**
         * 拖动过程中更新弹窗位置
         */
        header.addEventListener("pointermove", function (event) {
            if (!isDragging) {
                return;
            }

            const deltaX = event.clientX - startPointerX;
            const deltaY = event.clientY - startPointerY;

            const rect = dialog.getBoundingClientRect();

            let nextLeft = startDialogX + deltaX;
            let nextTop = startDialogY + deltaY;

            // 限制弹窗不能拖出浏览器窗口
            const maxLeft = window.innerWidth - rect.width;
            const maxTop = window.innerHeight - rect.height;

            nextLeft = Math.max(0, Math.min(nextLeft, maxLeft));
            nextTop = Math.max(0, Math.min(nextTop, maxTop));

            dialog.style.left = `${nextLeft}px`;
            dialog.style.top = `${nextTop}px`;
        });

        /**
         * 结束拖动
         */
        function stopDragging(event) {
            if (!isDragging) {
                return;
            }

            isDragging = false;

            if (header.hasPointerCapture(event.pointerId)) {
                header.releasePointerCapture(event.pointerId);
            }
        }

        header.addEventListener("pointerup", stopDragging);
        header.addEventListener("pointercancel", stopDragging);
        header.addEventListener("lostpointercapture", function () {
            isDragging = false;
        });
    }

    /**
     * 初始化页面上的所有公共弹窗
     */
    function initializeAppDialogs() {
        document.querySelectorAll(".app-dialog").forEach(function (dialog) {
            bindDialogDragging(dialog);
        });
    }

    // 暴露统一打开方法，供各页面 JS 调用
    window.showAppDialog = showAppDialog;

    // 兼容脚本在 DOM 加载前或加载后执行
    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initializeAppDialogs,
            { once: true }
        );
    } else {
        initializeAppDialogs();
    }
})();