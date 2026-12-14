let catalog = [];
let inventory = [];
let currentFilter = "all";
let recommendedRecipes = [];
let currentRecipeSource = "all";
let recipeRequestId = 0;

// HTML 특수문자 처리
function escapeHTML(value) {
    return String(value ?? "").replace(
        /[&<>"']/g,
        char => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[char]
    );
}


// API 요청 공통 함수
async function request(url, options = {}) {

    const response = await fetch(url, options);

    const data = await response.json();

    if (!response.ok) {

        const detail = data.detail;

        if (Array.isArray(detail)) {
            throw new Error(
                detail.map(item => item.msg).join(", ")
            );
        }

        throw new Error(
            detail || "서버 요청에 실패했습니다."
        );
    }

    return data;
}


// 재료별 아이콘
const icons = {
    egg: "🥚",
    milk: "🥛",
    tofu: "🍱",
    onion: "🧅",
    potato: "🥔",
    carrot: "🥕",
    tomato: "🍅",
    apple: "🍎",
    banana: "🍌",
    cheese: "🧀",
    rice: "🍚",
    beef: "🥩",
    pork: "🥩",
    chicken: "🍗",
    mushroom: "🍄",
    cucumber: "🥒",
    green_onion: "🌱",
    kimchi: "🥬"
};


// 오늘 날짜 설정
function setToday() {

    const today = new Date();

    const year = today.getFullYear();

    const month = String(
        today.getMonth() + 1
    ).padStart(2, "0");

    const day = String(
        today.getDate()
    ).padStart(2, "0");

    const value = `${year}-${month}-${day}`;

    const purchased =
        document.getElementById("purchased");

    purchased.value = value;
    purchased.max = value;
}


// 등록 가능한 재료 불러오기
async function loadCatalog() {

    catalog = await request("/api/ingredients");

    const select =
        document.getElementById("ingredient-id");

    select.innerHTML =
        '<option value="">재료를 선택하세요</option>';

    catalog.forEach(item => {

        const option =
            document.createElement("option");

        option.value = item.id;
        option.textContent = item.ko;

        select.appendChild(option);
    });
}


// 기본 관리 일수 표시
function showShelfLife() {

    const id = document
        .getElementById("ingredient-id").value;

    const ingredient = catalog.find(
        item => item.id === id
    );

    const info = document
        .getElementById("shelf-life-info");

    if (!ingredient) {

        info.textContent =
            "재료를 선택하면 기본 관리 일수가 표시됩니다.";

        return;
    }

    info.textContent =
        `${ingredient.ko}의 기본 관리 일수: ` +
        `${ingredient.shelf_life}일 (추정치)`;
}


// 등록 메시지 표시
function showMessage(message, success = true) {

    const element =
        document.getElementById("form-message");

    element.textContent = message;

    element.className = success
        ? "message-success"
        : "message-error";
}


// 재료 등록
async function registerIngredient(event) {

    event.preventDefault();

    const button =
        document.getElementById("register-button");

    const payload = {

        ingredient_id: document
            .getElementById("ingredient-id").value,

        quantity: Number(
            document.getElementById("quantity").value
        ),

        purchased: document
            .getElementById("purchased").value || null,

        expiry: document
            .getElementById("expiry").value || null
    };

    button.disabled = true;

    try {

        await request("/api/inventory", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(payload)
        });

        document.getElementById(
            "ingredient-form"
        ).reset();

        setToday();
        showShelfLife();

        showMessage("재료가 정상적으로 등록되었습니다.");

        await refreshDashboard();

    } catch (error) {

        showMessage(error.message, false);

    } finally {

        button.disabled = false;
    }
}


// 냉장고 목록 불러오기
async function loadInventory() {

    inventory = await request("/api/inventory");

    updateStats();
    renderInventory();
}


// 통계 갱신
function updateStats() {

    const urgent = inventory.filter(
        item => item.remaining >= 0 &&
                item.remaining <= 3
    );

    const expired = inventory.filter(
        item => item.remaining < 0
    );

    document.getElementById(
        "total-count"
    ).textContent = inventory.length;

    document.getElementById(
        "urgent-count"
    ).textContent = urgent.length;

    document.getElementById(
        "expired-count"
    ).textContent = expired.length;
}


// 남은 일수 표시
function getStatus(remaining) {

    if (remaining < 0) {

        return {
            text: `${Math.abs(remaining)}일 경과`,
            className: "status-expired"
        };
    }

    if (remaining === 0) {

        return {
            text: "D-Day",
            className: "status-urgent"
        };
    }

    if (remaining <= 3) {

        return {
            text: `D-${remaining}`,
            className: "status-urgent"
        };
    }

    return {
        text: `D-${remaining}`,
        className: "status-normal"
    };
}


// 냉장고 목록 화면 생성
function renderInventory() {

    const container =
        document.getElementById("inventory-list");

    let items = inventory;

    if (currentFilter === "urgent") {

        items = inventory.filter(
            item => item.remaining >= 0 &&
                    item.remaining <= 3
        );
    }

    if (currentFilter === "expired") {

        items = inventory.filter(
            item => item.remaining < 0
        );
    }

    if (items.length === 0) {

        container.innerHTML =
            '<div class="empty">' +
            '해당하는 재료가 없습니다.' +
            '</div>';

        return;
    }

    container.innerHTML = items.map(item => {

        const status = getStatus(item.remaining);

        const icon =
            icons[item.ingredient_id] || "🥬";

        const source = item.manual
            ? "직접 입력"
            : "자동 추정";

        return `
            <article class="inventory-item">

                <div class="item-icon">
                    ${icon}
                </div>

                <div class="item-info">

                    <h3>${escapeHTML(item.name)}</h3>

                    <p>
                        수량: ${escapeHTML(item.quantity)}
                    </p>

                    <p>
                        구매일: ${escapeHTML(item.purchased)}
                    </p>

                    <p>
                        관리 기한: ${escapeHTML(item.expiry)}
                        (${source})
                    </p>

                </div>

                <span class="status ${status.className}">
                    ${status.text}
                </span>

                <button
                    type="button"
                    class="delete-button"
                    data-id="${Number(item.id)}">
                    삭제
                </button>

                <button
                    type="button"
                    class="edit-button"
                    data-id="${item.id}"
                    >
                    수정
                </button>

            </article>
        `;

    }).join("");
}


// 재료 삭제
async function deleteIngredient(id) {

    if (!confirm("해당 재료를 삭제하시겠습니까?")) {
        return;
    }

    try {

        await request(`/api/inventory/${id}`, {
            method: "DELETE"
        });

        await refreshDashboard();

    } catch (error) {

        alert(error.message);
    }
}


// 추천 레시피 불러오기

async function loadRecipes() {

    const container =
        document.getElementById("recipe-list");

    const summary =
        document.getElementById("recipe-summary");

    const requestId = ++recipeRequestId;

    summary.textContent =
        "추천 레시피를 불러오는 중입니다.";

    try {

        const data = await request(
            "/api/recipes/recommend?limit=20"
        );

        // 이전 요청이 늦게 도착한 경우 무시
        if (requestId !== recipeRequestId) {
            return;
        }

        recommendedRecipes =
            Array.isArray(data.recipes)
                ? data.recipes
                : [];

        renderRecipes();

    } catch (error) {

        if (requestId !== recipeRequestId) {
            return;
        }

        recommendedRecipes = [];

        summary.textContent =
            "레시피를 불러오지 못했습니다.";

        container.innerHTML = `

            <div class="recipe-empty-state">

                ${escapeHTML(
                    error.message ||
                    "레시피 서버 연결 오류"
                )}

            </div>

        `;

    }

}



// 추천 레시피 화면 생성

function renderRecipes() {

    const container =
        document.getElementById("recipe-list");

    const summary =
        document.getElementById("recipe-summary");

    const filteredRecipes =
        recommendedRecipes.filter(recipe => {

            if (currentRecipeSource === "all") {
                return true;
            }

            return (recipe.source || "local")
                === currentRecipeSource;

        });

    const publicCount =
        recommendedRecipes.filter(
            recipe => recipe.source === "food_api"
        ).length;

    const localCount =
        recommendedRecipes.length - publicCount;

    summary.textContent =
        `추천 ${filteredRecipes.length}개 · ` +
        `공공 ${publicCount}개 · 기본 ${localCount}개`;

    if (filteredRecipes.length === 0) {

        container.innerHTML = `

            <div class="recipe-empty-state">

                <strong>추천 레시피가 없습니다.</strong>

                <p>
                    식재료를 추가하거나
                    다른 레시피 분류를 선택해 주세요.
                </p>

            </div>

        `;

        return;

    }

    container.innerHTML =
        filteredRecipes.map(recipe => {

            const isPublic =
                recipe.source === "food_api";

            const sourceName = isPublic
                ? "식품안전나라"
                : "FRESH KEEP 기본 레시피";

            const imageUrl =
                safeRecipeImage(recipe.image);

            const rate = Math.min(
                100,
                Math.max(
                    0,
                    Number(recipe.match_rate) || 0
                )
            );

            const unknown = Array.isArray(recipe.unmatched)
                ? recipe.unmatched
                : [];

            const missing = Array.isArray(recipe.missing)
                ? recipe.missing.filter(
                    item => !unknown.includes(item)
                )
                : [];

            const urgent = Array.isArray(recipe.urgent)
                ? recipe.urgent
                : [];

            const urgentNames = urgent.map(item =>
                `${item.name} (D-${item.remaining})`
            );

            const timeText =
                recipe.time == null
                    ? "시간 정보 없음"
                    : `${recipe.time}분`;

            const difficultyText =
                recipe.difficulty || "난이도 정보 없음";

            return `

                <article class="public-recipe-card">

                    ${imageUrl ? `

                        <img
                            class="recipe-main-image"
                            src="${escapeHTML(imageUrl)}"
                            alt="${escapeHTML(recipe.name)}"
                            loading="lazy"
                            referrerpolicy="no-referrer">

                    ` : ""}

                    <div class="recipe-card-body">

                        <div class="recipe-card-top">

                            <span class="recipe-source
                                ${isPublic ? "source-public"
                                           : "source-local"}">

                                ${sourceName}

                            </span>

                            <span class="recipe-score">
                                추천 점수
                                ${escapeHTML(String(recipe.score))}
                            </span>

                        </div>

                        <h3 class="recipe-card-title">
                            ${escapeHTML(recipe.name)}
                        </h3>

                        <div class="recipe-meta">

                            <span>
                                ${escapeHTML(timeText)}
                            </span>

                            <span>
                                ${escapeHTML(difficultyText)}
                            </span>

                            ${recipe.category ? `
                                <span>
                                    ${escapeHTML(recipe.category)}
                                </span>
                            ` : ""}

                            ${recipe.method ? `
                                <span>
                                    ${escapeHTML(recipe.method)}
                                </span>
                            ` : ""}

                        </div>

                        <div class="recipe-match">

                            <div class="recipe-match-label">

                                <span>식재료 종류 일치율</span>

                                <strong>${rate}%</strong>

                            </div>

                            <progress
                                class="recipe-match-progress"
                                value="${rate}"
                                max="100"
                                aria-label="식재료 종류 일치율">
                            </progress>

                        </div>

                        <p class="recipe-cook-status">

                            ${recipe.can_cook
                                ? "관리 대상 필수 재료 종류 보유"
                                : "추가 재료 확인 필요"}

                        </p>

                        ${urgentNames.length ? `

                            <div class="recipe-ingredient-group">

                                <strong>우선 소비 재료</strong>

                                <div class="recipe-tags">

                                    ${renderRecipeTags(
                                        urgentNames,
                                        "tag-urgent",
                                        ""
                                    )}

                                </div>

                            </div>

                        ` : ""}

                        <div class="recipe-ingredient-group">

                            <strong>보유 재료</strong>

                            <div class="recipe-tags">

                                ${renderRecipeTags(
                                    recipe.matched,
                                    "tag-owned",
                                    "없음"
                                )}

                            </div>

                        </div>

                        <div class="recipe-ingredient-group">

                            <strong>부족 재료</strong>

                            <div class="recipe-tags">

                                ${renderRecipeTags(
                                    missing,
                                    "tag-missing",
                                    "없음"
                                )}

                            </div>

                        </div>

                        ${unknown.length ? `

                            <div class="recipe-ingredient-group">

                                <strong>
                                    보유 여부 확인 필요
                                </strong>

                                <div class="recipe-tags">

                                    ${renderRecipeTags(
                                        unknown,
                                        "tag-unknown",
                                        ""
                                    )}

                                </div>

                            </div>

                        ` : ""}

                        <details class="recipe-details">

                            <summary>
                                상세 레시피 보기
                            </summary>

                            <div class="recipe-details-content">

                                ${recipe.raw_ingredients ? `

                                    <h4>전체 식재료 및 수량</h4>

                                    <p class="recipe-raw-ingredients">
                                        ${escapeHTML(
                                            recipe.raw_ingredients
                                        )}
                                    </p>

                                ` : ""}

                                <h4>양념 및 조미료</h4>

                                <div class="recipe-tags">

                                    ${renderRecipeTags(
                                        recipe.seasonings,
                                        "tag-seasoning",
                                        "별도 정보 없음"
                                    )}

                                </div>

                                <h4>조리 방법</h4>

                                ${renderRecipeSteps(recipe.steps)}

                                ${isPublic ? `

                                    <p class="recipe-source-note">
                                        출처: 식품의약품안전처
                                        조리식품의 레시피 DB
                                        (COOKRCP01)
                                    </p>

                                ` : ""}

                            </div>

                        </details>

                    </div>

                </article>

            `;

        }).join("");

    // 이미지 서버 오류 시 깨진 이미지 숨김
    container.querySelectorAll(".recipe-main-image")
        .forEach(image => {

            image.addEventListener("error", () => {
                image.hidden = true;
            });

            if (image.complete && image.naturalWidth === 0) {
                image.hidden = true;
            }

        });

}



// 전체 대시보드 갱신
async function refreshDashboard() {

    const results = await Promise.allSettled([
        loadInventory(),
        loadRecipes()
    ]);

    if (results[0].status === "rejected") {

        document.getElementById(
            "inventory-list"
        ).textContent =
            "재료 목록을 불러오지 못했습니다.";
    }

    if (results[1].status === "rejected") {

        document.getElementById(
            "recipe-list"
        ).textContent =
            "추천 레시피를 불러오지 못했습니다.";
    }
}


// 페이지 최초 실행
document.addEventListener(
    "DOMContentLoaded",
    async () => {

        setToday();

        document.getElementById(
            "ingredient-form"
        ).addEventListener(
            "submit",
            registerIngredient
        );

        document.getElementById(
            "ingredient-id"
        ).addEventListener(
            "change",
            showShelfLife
        );

        document.getElementById(
            "inventory-list"
        ).addEventListener("click", event => {

            const button = event.target.closest(
                ".delete-button"
            );

            if (button) {
                deleteIngredient(
                    Number(button.dataset.id)
                );
            }
        });

        document.querySelectorAll(
            ".filter"
        ).forEach(button => {

            button.addEventListener("click", () => {

                currentFilter = button.dataset.filter;

                document.querySelectorAll(
                    ".filter"
                ).forEach(item => {

                    item.classList.remove("active");
                });

                button.classList.add("active");

                renderInventory();
            });
        });

        try {

            await loadCatalog();

        } catch (error) {

            showMessage(
                "재료 데이터를 불러오지 못했습니다.",
                false
            );

            document.getElementById(
                "register-button"
            ).disabled = true;
        }

        await refreshDashboard();
    }
);

let editingIngredient = null;


// 재료 수정 화면 열기
function openEditDialog(rowId) {

    const item = inventory.find(
        item => Number(item.id) === Number(rowId)
    );

    if (!item) {
        alert("재료 정보를 찾을 수 없습니다.");
        return;
    }

    editingIngredient = { ...item };

    document.getElementById("edit-id").value = item.id;

    document.getElementById("edit-name").textContent =
        item.name;

    document.getElementById("edit-quantity").value =
        item.quantity;

    document.getElementById("edit-expiry").value =
        item.expiry;

    document.getElementById("edit-expiry").min =
        item.purchased;

    document.getElementById("edit-message").textContent =
        "";

    document.getElementById("edit-dialog").showModal();
}


// 재료 수정 화면 닫기
function closeEditDialog() {

    document.getElementById("edit-dialog").close();

    editingIngredient = null;
}


// 재료 수정 요청
async function updateIngredient(event) {

    event.preventDefault();

    if (!editingIngredient) {
        return;
    }

    const rowId = document.getElementById("edit-id").value;

    const quantity = Number(
        document.getElementById("edit-quantity").value
    );

    const expiry = document.getElementById("edit-expiry").value;

    const message = document.getElementById("edit-message");

    const saveButton = document.getElementById("edit-save");

    const payload = {};

    if (!Number.isFinite(quantity) || quantity <= 0) {
        message.textContent = "수량은 0보다 커야 합니다.";
        return;
    }

    if (quantity !== Number(editingIngredient.quantity)) {
        payload.quantity = quantity;
    }

    if (expiry !== editingIngredient.expiry) {
        payload.expiry = expiry;
    }

    if (Object.keys(payload).length === 0) {
        message.textContent = "변경된 내용이 없습니다.";
        return;
    }

    saveButton.disabled = true;
    message.textContent = "저장 중입니다.";

    try {

        await request(
            `/api/inventory/${rowId}`,
            {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            }
        );

        closeEditDialog();

        await refreshDashboard();

    } catch (error) {

        message.textContent = error.message;

    } finally {

        saveButton.disabled = false;
    }
}


// 수정 버튼 및 모달 이벤트
document.addEventListener("DOMContentLoaded", () => {

    document.getElementById("edit-form")
        .addEventListener("submit", updateIngredient);

    document.getElementById("edit-close")
        .addEventListener("click", closeEditDialog);

    document.getElementById("edit-cancel")
        .addEventListener("click", closeEditDialog);

    document.getElementById("edit-dialog")
        .addEventListener("close", () => {
            editingIngredient = null;
        });

    document.getElementById("inventory-list")
        .addEventListener("click", event => {

            const button = event.target.closest(
                ".edit-button"
            );

            if (button) {
                openEditDialog(button.dataset.id);
            }
        });
});

// ==========================================
// AI 식재료 인식
// ==========================================

const AI_API_URL = "/api/recognize";

// API 연동 전 UI 테스트용
// 실제 API 연결 후 반드시 false로 변경
const AI_TEST_MODE = false;

const AI_MAX_FILE_SIZE = 10 * 1024 * 1024;

const AI_ALLOWED_TYPES = [
    "image/jpeg",
    "image/png",
    "image/webp"
];

let aiSelectedFile = null;
let aiPreviewUrl = null;
let aiCandidates = [];
let aiSelectedCandidate = null;


// AI 인식 결과 초기화
function resetAIResults() {

    aiCandidates = [];
    aiSelectedCandidate = null;

    document.getElementById("ai-results").hidden = true;

    document.getElementById("ai-candidates").innerHTML = "";

    document.getElementById("ai-select-button").disabled = true;
}


// 이미지 초기화
function resetAIImage() {

    aiSelectedFile = null;

    if (aiPreviewUrl) {
        URL.revokeObjectURL(aiPreviewUrl);
        aiPreviewUrl = null;
    }

    document.getElementById("ai-image").value = "";

    document.getElementById("ai-preview")
        .removeAttribute("src");

    document.getElementById("ai-preview-box").hidden = true;

    document.getElementById("ai-analyze-button").disabled = true;

    document.getElementById("ai-file-name").textContent = "";

    document.getElementById("ai-message").textContent = "";

    resetAIResults();
}


// 이미지 선택 및 검증
function handleAIImage(event) {

    const file = event.target.files[0];

    resetAIImage();

    if (!file) {
        return;
    }

    const message = document.getElementById("ai-message");

    if (!AI_ALLOWED_TYPES.includes(file.type)) {

        message.textContent =
            "JPG, PNG, WEBP 이미지 파일만 사용할 수 있습니다.";

        return;
    }

    if (file.size > AI_MAX_FILE_SIZE) {

        message.textContent =
            "이미지 파일은 10MB 이하여야 합니다.";

        return;
    }

    if (file.size === 0) {

        message.textContent =
            "비어 있는 이미지 파일입니다.";

        return;
    }

    aiSelectedFile = file;

    aiPreviewUrl = URL.createObjectURL(file);

    document.getElementById("ai-preview").src =
        aiPreviewUrl;

    document.getElementById("ai-preview-box").hidden =
        false;

    document.getElementById("ai-file-name").textContent =
        file.name;

    document.getElementById("ai-analyze-button").disabled =
        false;

    message.textContent = "사진 선택 완료";
}


// AI 인식 요청
async function analyzeAIImage() {

    if (!aiSelectedFile) {
        return;
    }

    resetAIResults();

    const message = document.getElementById("ai-message");

    const analyzeButton =
        document.getElementById("ai-analyze-button");

    const imageInput =
        document.getElementById("ai-image");

    const removeButton =
        document.getElementById("ai-remove-image");

    analyzeButton.disabled = true;
    imageInput.disabled = true;
    removeButton.disabled = true;

    message.textContent =
        "AI가 식재료를 분석하고 있습니다.";

    try {

        let results;

        if (AI_TEST_MODE) {

            // 실제 AI 결과가 아닌 UI 테스트 데이터
            results = [
                {
                    id: "egg",
                    ko: "달걀",
                    score: 0.92
                },
                {
                    id: "potato",
                    ko: "감자",
                    score: 0.05
                },
                {
                    id: "onion",
                    ko: "양파",
                    score: 0.03
                }
            ];

        } else {

            const formData = new FormData();

            formData.append("file", aiSelectedFile);

            const response = await fetch(AI_API_URL, {
                method: "POST",
                body: formData
            });

            const data = await response.json();

            if (!response.ok) {

                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : "AI 분석 요청에 실패했습니다."
                );
            }

            results = data;
        }

        if (!Array.isArray(results) || results.length === 0) {

            throw new Error(
                "AI 인식 결과가 없습니다."
            );
        }

        aiCandidates = results.filter(item =>

            item &&
            typeof item.id === "string" &&
            typeof item.ko === "string" &&
            typeof item.score === "number" &&
            Number.isFinite(item.score) &&
            item.score >= 0 &&
            item.score <= 1

        ).slice(0, 3);

        if (aiCandidates.length === 0) {

            throw new Error(
                "올바른 AI 인식 결과를 받지 못했습니다."
            );
        }

        renderAICandidates();

        message.textContent = AI_TEST_MODE

            ? "테스트 모드: 실제 AI 분석 결과가 아닙니다."

            : "분석 완료! 등록할 재료를 선택해 주세요.";

    } catch (error) {

        resetAIResults();

        message.textContent =
            `AI 분석 실패: ${error.message}`;

    } finally {

        analyzeButton.disabled = !aiSelectedFile;
        imageInput.disabled = false;
        removeButton.disabled = false;
    }
}


// AI 후보 화면 출력
function renderAICandidates() {

    const container =
        document.getElementById("ai-candidates");

    container.innerHTML = "";

    aiCandidates.forEach((candidate, index) => {

        const score = candidate.score * 100;

        const label = document.createElement("label");

        label.className = "ai-candidate";

        const radio = document.createElement("input");

        radio.type = "radio";
        radio.name = "ai-candidate";
        radio.value = String(index);

        const info = document.createElement("div");

        info.className = "ai-candidate-info";

        const name = document.createElement("strong");

        name.textContent = candidate.ko;

        const track = document.createElement("div");

        track.className = "ai-score-track";

        const fill = document.createElement("div");

        fill.className = "ai-score-fill";
        fill.style.width = `${score}%`;

        track.appendChild(fill);

        info.append(name, track);

        const scoreText = document.createElement("span");

        scoreText.className = "ai-score";
        scoreText.textContent = `${score.toFixed(1)}%`;

        radio.addEventListener("change", () => {

            aiSelectedCandidate = candidate;

            document.getElementById(
                "ai-select-button"
            ).disabled = false;
        });

        label.append(radio, info, scoreText);

        container.appendChild(label);
    });

    document.getElementById("ai-results").hidden = false;
}


// 기존 재료 등록 폼과 연결
function selectAIIngredient() {

    if (!aiSelectedCandidate) {
        return;
    }

    const ingredientSelect =
        document.getElementById("ingredient-id");

    const quantityInput =
        document.getElementById("quantity");

    const exists = Array.from(
        ingredientSelect.options
    ).some(option =>
        option.value === aiSelectedCandidate.id
    );

    if (!exists) {

        document.getElementById("ai-message").textContent =
            "재료 카탈로그에 없는 재료입니다.";

        return;
    }

    ingredientSelect.value = aiSelectedCandidate.id;

    ingredientSelect.dispatchEvent(
        new Event("change", { bubbles: true })
    );

    document.getElementById("ingredient-form")
        .scrollIntoView({
            behavior: "smooth",
            block: "center"
        });

    quantityInput.focus({ preventScroll: true });

    document.getElementById("ai-message").textContent =
        `${aiSelectedCandidate.ko} 선택 완료. ` +
        "수량과 관리 기한을 확인한 뒤 등록해 주세요.";
}


// AI 화면 이벤트 연결
document.addEventListener("DOMContentLoaded", () => {

    document.getElementById("ai-image")
        .addEventListener("change", handleAIImage);

    document.getElementById("ai-remove-image")
        .addEventListener("click", resetAIImage);

    document.getElementById("ai-analyze-button")
        .addEventListener("click", analyzeAIImage);

    document.getElementById("ai-select-button")
        .addEventListener("click", selectAIIngredient);

    document.getElementById("ai-preview")
        .addEventListener("error", () => {

            resetAIImage();

            document.getElementById("ai-message").textContent =
                "이미지를 읽을 수 없습니다.";
        });
});


function safeRecipeImage(value) {

    if (!value) {
        return "";
    }

    try {

        const url = new URL(value);

        const allowedHosts = [
            "food safetykorea.go.kr".replace(" ", "")
        ];

        const allowedHost = allowedHosts.some(host =>
            url.hostname === host ||
            url.hostname.endsWith("." + host)
        );

        if (!allowedHost) {
            return "";
        }

        if (url.protocol === "http:") {
            url.protocol = "https:";
        }

        if (url.protocol !== "https:") {
            return "";
        }

        return url.href;

    } catch {

        return "";

    }

}


function renderRecipeTags(items, className, emptyText) {

    if (!Array.isArray(items) || items.length === 0) {

        return `
            <span class="recipe-empty-text">
                ${escapeHTML(emptyText)}
            </span>
        `;

    }

    return items.map(item => `

        <span class="recipe-tag ${className}">
            ${escapeHTML(String(item))}
        </span>

    `).join("");

}


function renderRecipeSteps(steps) {

    if (!Array.isArray(steps) || steps.length === 0) {

        return "<p>제공된 조리 과정이 없습니다.</p>";

    }

    return `

        <ol class="recipe-step-list">

            ${steps.map(step => `

                <li>${escapeHTML(String(step))}</li>

            `).join("")}

        </ol>

    `;

}


document.addEventListener("DOMContentLoaded", () => {

    const filters =
        document.querySelectorAll(".recipe-filter");

    filters.forEach(button => {

        button.addEventListener("click", () => {

            currentRecipeSource =
                button.dataset.recipeSource;

            filters.forEach(item => {

                const active = item === button;

                item.classList.toggle(
                    "active",
                    active
                );

                item.setAttribute(
                    "aria-pressed",
                    String(active)
                );

            });

            renderRecipes();

        });

    });

});
