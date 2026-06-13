document.addEventListener("DOMContentLoaded", function () {
  const snippetContainer = document.getElementById("code-challenge-snippet");
  const codeScript = document.getElementById("tokenized-challenge-code");
  const blanksScript = document.getElementById("tokenized-challenge-blanks");
  const hiddenInput = document.getElementById("code-challenge-blanks");
  const wordBankEl = document.getElementById("code-challenge-word-bank");
  const feedbackEl = document.getElementById("code-challenge-feedback");
  const resetButton = document.getElementById("code-challenge-reset-btn");
  const checkButton = document.getElementById("code-challenge-check-btn");

  if (!snippetContainer || !codeScript || !blanksScript || !hiddenInput) {
    return;
  }

  const codeText = JSON.parse(codeScript.textContent || '""') || "";
  const blanks = JSON.parse(blanksScript.textContent || "[]") || [];
  let slotAssignments = {};

  // Initialize blanks with assigned values
  blanks.forEach((blank) => {
    blank.assigned = blank.assigned || "";
  });

  // Tokenize code using EXACT same logic as instructor view
  function tokenizeCode(text) {
    const regex = /(\s+|[A-Za-z0-9_]+|[^A-Za-z0-9_\s]+)/g;
    const result = [];
    let match;
    let charIndex = 0;
    let tokenCounter = 0;
    let wordCounter = 0;
    while ((match = regex.exec(text))) {
      const value = match[0];
      const isWhitespace = /^\s+$/.test(value);
      const isWord = /^[A-Za-z0-9_]+$/.test(value);
      result.push({
        text: value,
        isWhitespace,
        isWord,
        start: charIndex,
        length: value.length,
        tokenIndex: isWhitespace ? null : tokenCounter++,
        wordIndex: isWhitespace || !isWord ? null : wordCounter++,
      });
      charIndex += value.length;
    }
    return result;
  }

  const tokens = tokenizeCode(codeText);

  // Create blankMap using tokenIndex - EXACT same logic as instructor preview
  // Also create fallback map using (start, text) for cases where tokenIndex doesn't match
  // NOTE: Do NOT use word_index in fallback as it's the same for all instances of the same word
  const blankMap = new Map();
  const fallbackMap = new Map();
  
  // First pass: reconstruct token_index for blanks that don't have it (legacy data)
  blanks.forEach((blank) => {
    const tokenIndex = blank.token_index !== undefined && blank.token_index !== null 
      ? blank.token_index 
      : (blank.tokenIndex !== undefined && blank.tokenIndex !== null ? blank.tokenIndex : null);
    
    // If token_index is missing, try to reconstruct it
    if (tokenIndex === null || tokenIndex === undefined) {
      const start = blank.start !== undefined && blank.start !== null ? blank.start : null;
      const text = blank.text || '';
      const wordIndex = blank.word_index !== undefined && blank.word_index !== null ? blank.word_index : null;
      
      // Method 1: Try matching by (start, text) - most reliable
      if (start !== null && text) {
        const matchingToken = tokens.find(t => 
          t.start === start && 
          t.text === text && 
          t.tokenIndex !== null
        );
        if (matchingToken) {
          blank.token_index = matchingToken.tokenIndex;
          console.log('✓ Reconstructed token_index for blank using (start, text):', { 
            blank: { text, start, word_index: wordIndex }, 
            token_index: matchingToken.tokenIndex,
            token: { tokenIndex: matchingToken.tokenIndex, wordIndex: matchingToken.wordIndex, start: matchingToken.start, text: matchingToken.text }
          });
        } else {
          // Method 2: Try matching by word_index as last resort (WARNING: may be incorrect for repeated words)
          if (wordIndex !== null && text) {
            const matchingTokenByWord = tokens.find(t => 
              t.wordIndex === wordIndex && 
              t.text === text &&
              t.tokenIndex !== null
            );
            if (matchingTokenByWord) {
              blank.token_index = matchingTokenByWord.tokenIndex;
              console.warn('⚠ WARNING: Reconstructed token_index using word_index (may be incorrect for repeated words):', {
                blank: { text, start, word_index: wordIndex },
                token_index: matchingTokenByWord.tokenIndex,
                token: { tokenIndex: matchingTokenByWord.tokenIndex, wordIndex: matchingTokenByWord.wordIndex, start: matchingTokenByWord.start, text: matchingTokenByWord.text }
              });
            } else {
              console.error('✗ Cannot reconstruct token_index for blank (tried start+text and word_index):', blank);
            }
          } else {
            console.error('✗ Cannot reconstruct token_index for blank (missing start, text, or word_index):', blank);
          }
        }
      } else {
        console.error('✗ Cannot reconstruct token_index for blank (missing start or text):', blank);
      }
    }
  });

  // Second pass: build maps with reconstructed token_index
  blanks.forEach((blank) => {
    const tokenIndex = blank.token_index !== undefined && blank.token_index !== null 
      ? blank.token_index 
      : (blank.tokenIndex !== undefined && blank.tokenIndex !== null ? blank.tokenIndex : null);
    
    if (tokenIndex !== undefined && tokenIndex !== null) {
      blankMap.set(Number(tokenIndex), blank);
    } else {
      console.warn('Blank still missing token_index after reconstruction:', blank);
    }
    
    // Create fallback key: (start, text) - NOT word_index as it's not unique
    const start = blank.start !== undefined && blank.start !== null ? blank.start : null;
    const text = blank.text || '';
    if (start !== null && text) {
      const fallbackKey = `${start}_${text}`;
      fallbackMap.set(fallbackKey, blank);
    }
  });

  // Validate that tokenIndex values in blanks match the tokenized code
  const mismatchedBlanks = [];
  blanks.forEach((blank) => {
    const tokenIndex = blank.token_index !== undefined && blank.token_index !== null 
      ? blank.token_index 
      : (blank.tokenIndex !== undefined && blank.tokenIndex !== null ? blank.tokenIndex : null);
    
    if (tokenIndex !== null && tokenIndex !== undefined) {
      const token = tokens.find(t => t.tokenIndex === Number(tokenIndex));
      if (!token) {
        mismatchedBlanks.push({ blank, tokenIndex });
      } else {
        // Verify the text matches
        if (token.text !== blank.text) {
          mismatchedBlanks.push({ blank, tokenIndex, expectedText: blank.text, actualText: token.text });
        }
      }
    }
  });

  console.log('=== CODE CHALLENGE DEBUG ===');
  console.log('Loaded blanks from database:', blanks.length);
  console.log('Blank map size (blanks with valid token_index):', blankMap.size);
  console.log('Fallback map size:', fallbackMap.size);
  console.log('Tokens count:', tokens.length);
  console.log('Code text length:', codeText.length);
  console.log('Code text (first 200 chars):', JSON.stringify(codeText.substring(0, 200)));
  console.log('Code text (repr):', JSON.stringify(codeText));
  
  // Show all blanks with their token_index status
  console.log('All blanks after reconstruction:', blanks.map(b => {
    const tokenIdx = b.token_index !== undefined ? b.token_index : b.tokenIndex;
    return {
      token_index: tokenIdx,
      word_index: b.word_index,
      text: b.text,
      start: b.start,
      hasTokenIndex: tokenIdx !== null && tokenIdx !== undefined,
      inBlankMap: tokenIdx !== null && tokenIdx !== undefined && blankMap.has(Number(tokenIdx))
    };
  }));
  
  // Show tokens that should have blanks
  console.log('Tokens with tokenIndex:', tokens.filter(t => t.tokenIndex !== null).map(t => ({
    tokenIndex: t.tokenIndex,
    wordIndex: t.wordIndex,
    text: t.text,
    start: t.start,
    hasBlank: blankMap.has(t.tokenIndex)
  })));
  
  // Check if tokenIndex values match
  const matchedByTokenIndex = blanks.filter(b => {
    const tokenIdx = b.token_index !== undefined ? b.token_index : b.tokenIndex;
    if (tokenIdx === null || tokenIdx === undefined) return false;
    return tokens.some(t => t.tokenIndex === Number(tokenIdx));
  });
  console.log('Blanks that match by tokenIndex:', matchedByTokenIndex.length, 'out of', blanks.length);
  
  // Check which blanks will actually be displayed
  const blanksToDisplay = tokens.filter(t => t.tokenIndex !== null && blankMap.has(t.tokenIndex));
  console.log('Blanks that will be displayed:', blanksToDisplay.length);
  console.log('Blanks to display details:', blanksToDisplay.map(t => ({
    tokenIndex: t.tokenIndex,
    text: t.text,
    blank: blankMap.get(t.tokenIndex)
  })));
  
  if (mismatchedBlanks.length > 0) {
    console.warn('⚠ Mismatched blanks detected:', mismatchedBlanks);
    console.warn('This may indicate code text differences.');
  }
  
  if (blankMap.size === 0) {
    console.error('❌ ERROR: No blanks in blankMap! Blanks will not be displayed.');
    console.error('This means either:');
    console.error('1. Blanks in database don\'t have token_index');
    console.error('2. Code text is different, causing tokenIndex mismatch');
    console.error('3. Reconstruction failed');
  } else if (blankMap.size < blanks.length) {
    console.warn('⚠ WARNING: Some blanks are missing from blankMap:', blanks.length - blankMap.size);
  }
  
  console.log('=== END DEBUG ===');

  function renderSnippet() {
    // Reset logging flag for this render
    renderSnippet._loggedMissing = false;
    
    if (!snippetContainer) {
      return;
    }
    snippetContainer.innerHTML = "";
    if (!tokens.length) {
      return;
    }
    const fragment = document.createDocumentFragment();
    tokens.forEach((token) => {
      if (token.isWhitespace) {
        fragment.appendChild(document.createTextNode(token.text));
        return;
      }
      // Match by tokenIndex ONLY - EXACT same as instructor preview
      // Do NOT use fallback matching as it can cause incorrect matches
      const blankInfo = blankMap.get(token.tokenIndex);
      
      // Log if we expected a blank but didn't find it (only log once per render to avoid spam)
      if (!blankInfo && token.tokenIndex !== null && !renderSnippet._loggedMissing) {
        // Check if any blank has this tokenIndex (for debugging)
        const blankWithThisTokenIndex = blanks.find(b => {
          const tokenIdx = b.token_index !== undefined ? b.token_index : b.tokenIndex;
          return tokenIdx === token.tokenIndex;
        });
        if (blankWithThisTokenIndex) {
          console.error(`❌ ERROR: Blank with token_index ${token.tokenIndex} exists but not in blankMap!`, {
            blank: blankWithThisTokenIndex,
            token: { tokenIndex: token.tokenIndex, text: token.text, start: token.start, wordIndex: token.wordIndex }
          });
        }
        renderSnippet._loggedMissing = true;
      }
      
      if (blankInfo) {
        const slot = document.createElement("span");
        slot.className = "code-challenge-slot";
        slot.dataset.blankIndex = token.tokenIndex;
        const assigned = slotAssignments[token.tokenIndex] || blankInfo.assigned;
        slot.textContent = assigned || "______";
        slot.addEventListener("dragover", (event) => event.preventDefault());
        slot.addEventListener("drop", (event) => {
          event.preventDefault();
          const draggedWord = event.dataTransfer.getData("text/plain");
          const index = Number(slot.dataset.blankIndex);
          if (!draggedWord || Number.isNaN(index)) {
            return;
          }
          slotAssignments[index] = draggedWord;
          slot.textContent = draggedWord;
          slot.classList.add("code-challenge-slot-filled");
          const targetBlank = blanks.find((blank) => {
            const tokenIdx = blank.token_index !== undefined && blank.token_index !== null 
              ? blank.token_index 
              : (blank.tokenIndex !== undefined && blank.tokenIndex !== null ? blank.tokenIndex : null);
            return tokenIdx === index;
          });
          if (targetBlank) {
            targetBlank.assigned = draggedWord;
          }
          updateHiddenField();
          renderSnippet();
          if (feedbackEl) {
            feedbackEl.textContent = "";
          }
        });
        slot.addEventListener("dblclick", () => {
          const index = Number(slot.dataset.blankIndex);
          slotAssignments[index] = "";
          const targetBlank = blanks.find((blank) => {
            const tokenIdx = blank.token_index !== undefined && blank.token_index !== null 
              ? blank.token_index 
              : (blank.tokenIndex !== undefined && blank.tokenIndex !== null ? blank.tokenIndex : null);
            return tokenIdx === index;
          });
          if (targetBlank) {
            targetBlank.assigned = "";
          }
          updateHiddenField();
          renderSnippet();
        });
        fragment.appendChild(slot);
      } else {
        const span = document.createElement("span");
        span.textContent = token.text;
        fragment.appendChild(span);
      }
    });
    snippetContainer.appendChild(fragment);
  }

  function populateWordBank() {
    if (!wordBankEl) {
      return;
    }
    wordBankEl.innerHTML = "";
    blanks.forEach((blank) => {
      if (!blank.text) {
        return;
      }
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "word-chip";
      chip.textContent = blank.text;
      chip.draggable = true;
      chip.dataset.word = blank.text;
      chip.addEventListener("dragstart", (event) => {
        event.dataTransfer.setData("text/plain", blank.text);
      });
      wordBankEl.appendChild(chip);
    });
  }

  function updateHiddenField() {
    if (!hiddenInput) {
      return;
    }
    hiddenInput.value = JSON.stringify(
      blanks.map((blank) => {
        const tokenIdx = blank.token_index !== undefined && blank.token_index !== null 
          ? blank.token_index 
          : (blank.tokenIndex !== undefined && blank.tokenIndex !== null ? blank.tokenIndex : null);
        return {
          token_index: tokenIdx,
          word_index: blank.word_index,
          text: blank.text,
          start: blank.start,
          length: blank.length,
          assigned: blank.assigned || "",
        };
      })
    );
  }

  function resetChallenge() {
    slotAssignments = {};
    blanks.forEach((blank) => {
      blank.assigned = "";
    });
    updateHiddenField();
    renderSnippet();
    if (feedbackEl) {
      feedbackEl.textContent = "";
    }
  }

  function checkAnswers() {
    if (!blanks.length) {
      if (feedbackEl) {
        feedbackEl.textContent = "No blanks have been configured for this challenge yet.";
      }
      return;
    }
    const missing = blanks.some((blank) => {
      const tokenIdx = blank.token_index !== undefined && blank.token_index !== null 
        ? blank.token_index 
        : (blank.tokenIndex !== undefined && blank.tokenIndex !== null ? blank.tokenIndex : null);
      const assigned = slotAssignments[tokenIdx] || blank.assigned;
      return !assigned;
    });
    if (missing) {
      if (feedbackEl) {
        feedbackEl.textContent = "Fill every blank before checking.";
        feedbackEl.classList.remove("text-green-500");
        feedbackEl.classList.add("text-red-500");
      }
      return;
    }
    const incorrect = blanks.some((blank) => {
      const tokenIdx = blank.token_index !== undefined && blank.token_index !== null 
        ? blank.token_index 
        : (blank.tokenIndex !== undefined && blank.tokenIndex !== null ? blank.tokenIndex : null);
      const assigned = slotAssignments[tokenIdx] || blank.assigned;
      return assigned !== blank.text;
    });
    if (!incorrect) {
      if (feedbackEl) {
        feedbackEl.textContent = "All blanks filled correctly!";
        feedbackEl.classList.remove("text-red-500");
        feedbackEl.classList.add("text-green-500");
      }
    } else if (feedbackEl) {
      feedbackEl.textContent = "Some answers are incorrect. Submit when ready or keep trying.";
      feedbackEl.classList.remove("text-green-500");
      feedbackEl.classList.add("text-red-500");
    }

    // Keep student preview blank after checking (same as instructor)
    slotAssignments = {};
    blanks.forEach((blank) => {
      blank.assigned = "";
    });
    updateHiddenField();
    renderSnippet();
    populateWordBank();
  }

  resetButton?.addEventListener("click", resetChallenge);
  checkButton?.addEventListener("click", checkAnswers);

  updateHiddenField();
  populateWordBank();
  renderSnippet();
});
