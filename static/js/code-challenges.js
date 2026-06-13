(() => {
  const phraseList = document.getElementById("code-phrase-list");
  const challengeIdInput = document.getElementById("challenge-id-input");
  const challengeTitleInput = document.getElementById("challenge-title-input");
  const challengeInstructionsInput = document.getElementById("challenge-instructions-input");
  const challengePointsInput = document.getElementById("challenge-points-input");
  const challengeAttemptsInput = document.getElementById("challenge-attempts-input");
  const challengeActiveInput = document.getElementById("challenge-is-active-input");
  const phrasesDataInput = document.getElementById("phrases-data-input");
  const codeSourceInput = document.getElementById("code-source-input");
  const nextPhraseLabel = document.getElementById("code-source-next-phrase");
  const challengeTimerRequiredInput = document.getElementById("challenge-timer-required-input");
  let phraseSelectionIndex = 0;
  const draggableClass = "code-challenge-card";
  const challengeTimerState = { expired: false };
  window.challengeTimerState = challengeTimerState;

  const createPhraseRow = (phrase = {}) => {
    const row = document.createElement("div");
    row.className = "code-phrase-row flex flex-col sm:flex-row sm:items-center gap-2 bg-gray-50 dark:bg-gray-900 border border-dashed border-gray-200 dark:border-gray-700 rounded-xl p-3";
    row.innerHTML = `
      <input type="text" class="w-full sm:w-1/2 rounded-lg border border-gray-300 dark:border-gray-600 px-3 py-2 focus:border-blue-500"
             placeholder="Phrase text" value="${phrase.text || ""}" data-phrase-field="text" required>
      <div class="flex gap-2 flex-1 items-center">
        <div class="flex items-center gap-2 flex-1">
          <label class="text-xs text-gray-600 dark:text-gray-400">Color</label>
          <input type="color" class="w-12 h-9 border border-gray-300 dark:border-gray-600 rounded-lg" value="${phrase.color || "#fbbf24"}" data-phrase-field="color">
        </div>
        <div class="flex items-center gap-2 flex-1">
          <input type="text" class="w-full rounded-lg border border-gray-300 dark:border-gray-600 px-3 py-2 text-xs"
                 placeholder="Hint (optional)" value="${phrase.hint || ""}" data-phrase-field="hint">
        </div>
        <div class="flex flex-col gap-1">
          <button type="button" class="px-2 py-1 text-xs font-semibold text-gray-600 dark:text-gray-300 bg-gray-100 dark:bg-gray-800 rounded-md hover:bg-gray-200 dark:hover:bg-gray-700 transition"
                  onclick="moveCodePhraseRow(this, -1)">
            ↑
          </button>
          <button type="button" class="px-2 py-1 text-xs font-semibold text-gray-600 dark:text-gray-300 bg-gray-100 dark:bg-gray-800 rounded-md hover:bg-gray-200 dark:hover:bg-gray-700 transition"
                  onclick="moveCodePhraseRow(this, 1)">
            ↓
          </button>
        </div>
        <button type="button" class="px-3 py-1 text-xs font-semibold text-red-600 hover:text-white hover:bg-red-500 rounded-lg transition"
                onclick="removeCodePhraseRow(this)">
          Remove
        </button>
      </div>
      <div class="flex flex-wrap gap-3 items-center mt-2 w-full text-xs">
        <label class="inline-flex items-center gap-1 text-gray-600 dark:text-gray-300">
          <input type="checkbox" class="h-4 w-4 rounded border-gray-300 dark:border-gray-600 focus:ring-indigo-500"
                 data-phrase-field="or_group_selector">
          Mark for OR group
        </label>
        <input type="text" data-phrase-field="or_group_name" value="${phrase.or_group || ""}"
               class="flex-1 min-w-[160px] rounded-lg border border-gray-300 dark:border-gray-600 px-2 py-1 text-xs bg-white dark:bg-gray-900 focus:outline-none focus:ring-2 focus:ring-indigo-400"
               placeholder="Shared group name (optional)">
      </div>
    `;
    return row;
  };

  const getPhraseRows = () => (phraseList ? Array.from(phraseList.children) : []);

  const findFirstEmptyRowIndex = (rows) => {
    for (let i = 0; i < rows.length; i++) {
      const textInput = rows[i].querySelector("[data-phrase-field='text']");
      if (!textInput || !textInput.value.trim()) {
        return i;
      }
    }
    return -1;
  };

  const updateNextPhraseLabel = () => {
    if (!nextPhraseLabel) {
      return;
    }
    const rows = getPhraseRows();
    if (!rows.length) {
      nextPhraseLabel.textContent = "Next: Phrase 1";
      return;
    }
    const displayIndex = Math.min(phraseSelectionIndex, rows.length - 1);
    nextPhraseLabel.textContent = `Next: Phrase ${displayIndex + 1} of ${rows.length}`;
  };

  const ensurePhraseSelectionBounds = () => {
    const rows = getPhraseRows();
    if (!rows.length) {
      phraseSelectionIndex = 0;
      updateNextPhraseLabel();
      return;
    }
    const emptyIndex = findFirstEmptyRowIndex(rows);
    phraseSelectionIndex = emptyIndex === -1 ? rows.length - 1 : emptyIndex;
    updateNextPhraseLabel();
  };

  const getSelectedOrGroupRows = () => {
    return getPhraseRows().filter((row) => {
      const selector = row.querySelector("[data-phrase-field='or_group_selector']");
      return selector && selector.checked;
    });
  };

  window.assignOrGroupToSelected = function () {
    const rows = getSelectedOrGroupRows();
    if (!rows.length) {
      alert("Select at least one phrase to assign an OR group.");
      return;
    }
    const groupName = prompt("Enter a shared OR group name (e.g. Step A):", "");
    const normalized = (groupName || "").trim();
    if (!normalized) {
      return;
    }
    rows.forEach((row) => {
      const input = row.querySelector("[data-phrase-field='or_group_name']");
      if (input) {
        input.value = normalized;
      }
    });
  };

  window.clearSelectedOrGroup = function () {
    const rows = getSelectedOrGroupRows();
    if (!rows.length) {
      return;
    }
    rows.forEach((row) => {
      const input = row.querySelector("[data-phrase-field='or_group_name']");
      if (input) {
        input.value = "";
      }
      const selector = row.querySelector("[data-phrase-field='or_group_selector']");
      if (selector) {
        selector.checked = false;
      }
    });
  };

  const highlightPhraseRow = (row) => {
    if (!row) return;
    row.classList.add("ring-2", "ring-emerald-400");
    setTimeout(() => {
      row.classList.remove("ring-2", "ring-emerald-400");
    }, 900);
  };

  const assignSelectionToPhrase = (selectedText) => {
    if (!selectedText) {
      return;
    }
    const rows = getPhraseRows();
    if (!rows.length) {
      return;
    }
    const targetIndex = findFirstEmptyRowIndex(rows);
    if (targetIndex === -1) {
      return;
    }
    const row = rows[targetIndex];
    const textInput = row && row.querySelector("[data-phrase-field='text']");
    if (textInput) {
      textInput.value = selectedText.trim();
      highlightPhraseRow(row);
    }
    ensurePhraseSelectionBounds();
  };

  const handleCodeSourceSelection = () => {
    if (!codeSourceInput) {
      return;
    }
    const { selectionStart, selectionEnd } = codeSourceInput;
    if (selectionStart == null || selectionEnd == null || selectionStart === selectionEnd) {
      return;
    }
    const selectedText = codeSourceInput.value.slice(selectionStart, selectionEnd).trim();
    if (!selectedText) {
      return;
    }
    assignSelectionToPhrase(selectedText);
    codeSourceInput.setSelectionRange(selectionEnd, selectionEnd);
  };

  window.addCodePhraseRow = function (phrase = {}) {
    if (!phraseList) {
      return;
    }
    const row = createPhraseRow(phrase);
    phraseList.appendChild(row);
    ensurePhraseSelectionBounds();
    return row;
  };

  window.removeCodePhraseRow = function (button) {
    const row = button.closest(".code-phrase-row");
    if (row) {
      row.remove();
      ensurePhraseSelectionBounds();
    }
  };

  window.moveCodePhraseRow = function (button, direction) {
    const row = button.closest(".code-phrase-row");
    if (!row || !row.parentElement) {
      return;
    }
    const sibling = direction < 0 ? row.previousElementSibling : row.nextElementSibling;
    if (sibling && sibling.classList.contains("code-phrase-row")) {
      if (direction < 0) {
        row.parentElement.insertBefore(row, sibling);
      } else {
        row.parentElement.insertBefore(sibling, row);
      }
    }
    ensurePhraseSelectionBounds();
  };

  window.resetCodeChallengeForm = function () {
    if (challengeIdInput) challengeIdInput.value = "";
    if (challengeTitleInput) challengeTitleInput.value = "";
    if (challengeInstructionsInput) challengeInstructionsInput.value = "";
    if (challengePointsInput) challengePointsInput.value = "100";
    if (challengeAttemptsInput) challengeAttemptsInput.value = "3";
    if (challengeActiveInput) challengeActiveInput.value = "1";
    const timerInput = document.getElementById("challenge-timer-input");
    if (timerInput) timerInput.value = "0";
    if (challengeTimerRequiredInput) challengeTimerRequiredInput.checked = false;
    if (phrasesDataInput) phrasesDataInput.value = "";
    const lessonSelect = document.getElementById("challenge-lesson-input");
    if (lessonSelect) lessonSelect.value = "";
    if (phraseList) {
      phraseList.innerHTML = "";
    }
    if (codeSourceInput) {
      codeSourceInput.value = "";
    }
    window.resetPhraseSelectionProgress();
    if (!phraseList || phraseList.children.length > 0) return;
    window.addCodePhraseRow();
  };

  window.resetPhraseSelectionProgress = function () {
    phraseSelectionIndex = 0;
    ensurePhraseSelectionBounds();
  };

  window.loadCodeChallenge = function (challengeId) {
    if (!window.codeChallengesData || !Array.isArray(window.codeChallengesData)) {
      return;
    }
    const challenge = window.codeChallengesData.find((item) => item.id === challengeId);
    if (!challenge) return;

    window.resetCodeChallengeForm();
    if (challengeIdInput) challengeIdInput.value = challenge.id;
    if (challengeTitleInput) challengeTitleInput.value = challenge.title;
    if (challengeInstructionsInput) challengeInstructionsInput.value = challenge.instructions || "";
    if (challengePointsInput) challengePointsInput.value = challenge.points;
    if (challengeAttemptsInput) challengeAttemptsInput.value = challenge.max_attempts;
    if (challengeActiveInput) challengeActiveInput.value = challenge.is_active ? "1" : "0";
    const timerInput = document.getElementById("challenge-timer-input");
    if (timerInput) timerInput.value = challenge.timer_minutes ?? "0";
    if (challengeTimerRequiredInput) challengeTimerRequiredInput.checked = Boolean(challenge.timer_required);
    const lessonSelect = document.getElementById("challenge-lesson-input");
    if (lessonSelect) {
      lessonSelect.value = challenge.lesson_id || "";
    }

    if (phraseList) {
      phraseList.innerHTML = "";
    }
    window.resetPhraseSelectionProgress();
    challenge.phrases.forEach((phrase) => window.addCodePhraseRow(phrase));
  };

  window.prepareCodeChallengePayload = function () {
    if (!phraseList || !phrasesDataInput) {
      return true;
    }
    const rows = Array.from(phraseList.children);
    const data = rows.map((row) => {
      const textInput = row.querySelector("[data-phrase-field='text']");
      const colorInput = row.querySelector("[data-phrase-field='color']");
      const hintInput = row.querySelector("[data-phrase-field='hint']");
      const orGroupInput = row.querySelector("[data-phrase-field='or_group_name']");
      return {
        text: textInput ? textInput.value.trim() : "",
        color: colorInput ? colorInput.value : "#fbbf24",
        hint: hintInput ? hintInput.value.trim() : "",
        or_group: orGroupInput ? orGroupInput.value.trim() : "",
      };
    }).filter((phrase) => phrase.text);

    if (!data.length) {
      alert("Please add at least one phrase before saving.");
      return false;
    }

    phrasesDataInput.value = JSON.stringify(data);
    return true;
  };

  window.submitCodeChallengeAttempt = function () {
    const board = document.getElementById("phrase-board");
    const hiddenField = document.getElementById("ordered-phrases-input");
    if (!board || !hiddenField) {
      return true;
    }

    if (window.challengeTimerState?.expired) {
      alert("The timer for this challenge has expired.");
      return false;
    }

    const order = Array.from(board.querySelectorAll("[data-phrase-id]")).map((card) => {
      const value = parseInt(card.getAttribute("data-phrase-id"), 10);
      return Number.isNaN(value) ? null : value;
    }).filter((id) => id);

    if (!order.length) {
      alert("Drag at least one phrase before submitting.");
      return false;
    }

    hiddenField.value = JSON.stringify(order);
    return true;
  };

  let draggedCard = null;


  const handleDragStart = (event) => {
    draggedCard = event.currentTarget;
    event.dataTransfer.effectAllowed = "move";
  };

  const handleDragOver = (event) => {
    event.preventDefault();
    const board = event.currentTarget;
    const afterElement = getDragAfterElement(board, event.clientY);
    if (afterElement == null) {
      board.appendChild(draggedCard);
    } else {
      board.insertBefore(draggedCard, afterElement);
    }
  };

  const getDragAfterElement = (board, y) => {
    const draggableElements = [...board.querySelectorAll(`.${draggableClass}:not(.dragging)`)];
    const closest = draggableElements.reduce(
      (closestMatch, child) => {
        const box = child.getBoundingClientRect();
        const offset = y - box.top - box.height / 2;
        if (offset < 0 && offset > closestMatch.offset) {
          return { offset, element: child };
        }
        return closestMatch;
      },
      { offset: Number.NEGATIVE_INFINITY, element: null }
    );
    return closest.element;
  };

  const expireChallengeTimer = () => {
    challengeTimerState.expired = true;
    const board = document.getElementById("phrase-board");
    if (board) {
      board.classList.add("pointer-events-none", "opacity-60");
    }
    const submitBtn = document.querySelector("form button[type='submit']");
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.classList.add("opacity-60", "cursor-not-allowed");
    }
    const statusEl = document.getElementById("challenge-timer-status");
    if (statusEl) {
      statusEl.classList.remove("hidden");
    }
  };

  const initChallengeTimer = () => {
    const timerElement = document.getElementById("challenge-timer");
    if (!timerElement) {
      return;
    }
    const durationMinutes = Number(timerElement.dataset.durationMinutes);
    const startTimestamp = Number(timerElement.dataset.startTimestamp) || Date.now() / 1000;
    if (!durationMinutes || Number.isNaN(durationMinutes)) {
      return;
    }
    const durationSeconds = durationMinutes * 60;
    const endTimestamp = startTimestamp + durationSeconds;
    const remainingEl = document.getElementById("challenge-time-remaining");

    const updateTimer = () => {
      const nowSeconds = Date.now() / 1000;
      const secondsLeft = Math.ceil(Math.max(0, endTimestamp - nowSeconds));
      if (remainingEl) {
        const minutes = Math.floor(secondsLeft / 60);
        const seconds = secondsLeft % 60;
        remainingEl.textContent = `${minutes}:${String(seconds).padStart(2, "0")}`;
      }
      if (secondsLeft <= 0) {
        expireChallengeTimer();
        clearInterval(timerInterval);
      }
    };

    const timerInterval = setInterval(updateTimer, 1000);
    updateTimer();
  };

  const initDraggableBoard = () => {
    const board = document.getElementById("phrase-board");
    if (!board) return;

    board.classList.add("space-y-3");

    const refreshCards = () => {
      board.querySelectorAll(`.${draggableClass}`).forEach((card) => {
        card.classList.add("rounded-xl", "px-4", "py-3");
        card.setAttribute("draggable", "true");
        card.addEventListener("dragstart", (event) => {
          card.classList.add("dragging");
          handleDragStart(event);
        });
        card.addEventListener("dragend", () => {
          card.classList.remove("dragging");
        });
      });
    };

    board.addEventListener("dragover", handleDragOver);
    refreshCards();
  };

  if (codeSourceInput) {
    ["mouseup", "touchend"].forEach((eventName) => {
      codeSourceInput.addEventListener(eventName, handleCodeSourceSelection);
    });
  }

  ensurePhraseSelectionBounds();

  document.addEventListener("DOMContentLoaded", () => {
    if (phraseList) {
      if (!phraseList.children.length) {
        window.addCodePhraseRow();
      }
    }
    initDraggableBoard();
    initChallengeTimer();
  });
})();

