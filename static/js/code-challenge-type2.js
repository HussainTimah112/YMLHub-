document.addEventListener('DOMContentLoaded', function () {
        const codeInput = document.getElementById('code-challenge-input');
        const tokenContainer = document.getElementById('code-challenge-tokenized');
        const tokenCodeElement = tokenContainer ? tokenContainer.querySelector('code') : null;
        const previewCode = document.getElementById('code-challenge-preview-code');
        const wordBank = document.getElementById('code-challenge-word-bank');
        const lineRows = document.getElementById('code-challenge-line-rows');
        const blanksField = document.getElementById('code-challenge-blanks');
        const resetBtn = document.getElementById('code-challenge-reset-btn');
        const checkBtn = document.getElementById('code-challenge-check-btn');
        const feedbackEl = document.getElementById('code-challenge-feedback');
        const initialBlanksEl = document.getElementById('code-challenge-initial-blanks');
        if (!codeInput || !tokenContainer || !tokenCodeElement || !previewCode || !wordBank) {
          return;
        }
        let tokens = [];
        let selectedBlanks = [];
        let slotAssignments = {};
        const initialData = initialBlanksEl ? JSON.parse(initialBlanksEl.textContent || '[]') : [];
        const normalizedInitial = initialData
          .map(entry => {
            const tokenIdx = entry.token_index ?? entry.tokenIndex;
            const wordIdx = entry.word_index ?? entry.wordIndex;
            const text = (entry.text || '').trim();
            if (!text || (tokenIdx === undefined && wordIdx === undefined)) {
              return null;
            }
            const tokenIndex = tokenIdx !== undefined && tokenIdx !== null ? Number(tokenIdx) : null;
            const wordIndex = wordIdx !== undefined && wordIdx !== null ? Number(wordIdx) : null;
            if (tokenIndex === null && wordIndex === null) {
              return null;
            }
            return {
              tokenIndex,
              wordIndex,
              text,
              start: Number(entry.start) || 0,
              length: Number(entry.length) || text.length,
              assigned: entry.assigned || ''
            };
          })
          .filter(Boolean);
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
        function renderTokens() {
          if (!tokenCodeElement) return;
          tokenCodeElement.innerHTML = '';
          if (!tokens.length) {
            return;
          }
          const frag = document.createDocumentFragment();
          const selectedTokenIndexes = new Set(selectedBlanks.map(b => b.tokenIndex));
          tokens.forEach(token => {
            if (token.isWhitespace) {
              frag.appendChild(document.createTextNode(token.text));
              return;
            }
            const span = document.createElement('span');
            const isSelected = selectedTokenIndexes.has(token.tokenIndex);
            if (isSelected) {
              span.textContent = '______';
              span.className = 'code-challenge-token code-challenge-token-selected';
            } else {
              span.textContent = token.text;
              span.className = 'code-challenge-token';
            }
            span.dataset.tokenIndex = token.tokenIndex;
            span.dataset.wordIndex = token.wordIndex !== null ? token.wordIndex : '';
            span.addEventListener('click', () => {
              toggleBlank(token.tokenIndex, token);
            });
            frag.appendChild(span);
          });
          tokenCodeElement.appendChild(frag);
        }

        function renderLineStructure() {
          if (!lineRows) {
            return;
          }
          lineRows.innerHTML = '';
          const lines = (codeInput.value || '').split('\n');
          lines.forEach((line, index) => {
            const row = document.createElement('div');
            row.className = 'code-challenge-line-row';
            const number = document.createElement('span');
            number.className = 'code-challenge-line-number';
            number.textContent = `${index + 1}`;
            const text = document.createElement('span');
            text.className = 'code-challenge-line-text';
            text.textContent = line || '⏎';
            row.appendChild(number);
            row.appendChild(text);
            lineRows.appendChild(row);
          });
        }
        function toggleBlank(tokenIndex, token) {
          // Validate tokenIndex is not null
          if (tokenIndex === null || tokenIndex === undefined) {
            console.error('❌ ERROR: Cannot toggle blank - tokenIndex is null/undefined!', { tokenIndex, token });
            return;
          }
          
          const existing = selectedBlanks.findIndex(blank => blank.tokenIndex === tokenIndex);
          if (existing >= 0) {
            selectedBlanks.splice(existing, 1);
            console.log('✓ Removed blank:', { tokenIndex, text: token.text });
          } else {
            // Ensure tokenIndex is valid
            if (token.tokenIndex !== tokenIndex) {
              console.warn('⚠ WARNING: token.tokenIndex does not match tokenIndex parameter:', {
                tokenTokenIndex: token.tokenIndex,
                parameterTokenIndex: tokenIndex,
                token
              });
            }
            selectedBlanks.push({
              tokenIndex,
              wordIndex: token.wordIndex,
              text: token.text,
              start: token.start,
              length: token.length,
            });
            console.log('✓ Added blank:', { tokenIndex, wordIndex: token.wordIndex, text: token.text, start: token.start });
          }
          slotAssignments = {};
          updateHiddenField();
          renderTokens();
          renderPreview();
          buildWordBank();
          renderLineStructure();
          updateSubmitButton();
        }
        function updateHiddenField() {
          if (!blanksField) {
            return;
          }
          
          // Re-tokenize to ensure tokens are current (in case code changed)
          const currentTokens = tokenizeCode(codeInput.value || '');
          
          const payload = selectedBlanks
            .slice()
            .sort((a, b) => (a.tokenIndex !== null ? a.tokenIndex : -1) - (b.tokenIndex !== null ? b.tokenIndex : -1));
          
          const enriched = payload.map(blank => {
            // tokenIndex should already be set from toggleBlank - validate it
            let tokenIndex = blank.tokenIndex;
            
            if (tokenIndex === null || tokenIndex === undefined) {
              console.error('❌ ERROR: Blank missing tokenIndex! This should not happen:', blank);
              // Try to find token by matching start position and text
              const matchingToken = currentTokens.find(t => 
                t.start === blank.start && 
                t.text === blank.text && 
                t.tokenIndex !== null
              );
              if (matchingToken) {
                tokenIndex = matchingToken.tokenIndex;
                console.warn('⚠ WARNING: Reconstructed tokenIndex for blank (code may have changed):', { blank, tokenIndex });
                // Update the blank in selectedBlanks so it has the correct tokenIndex
                const blankIndex = selectedBlanks.findIndex(b => b.start === blank.start && b.text === blank.text);
                if (blankIndex >= 0) {
                  selectedBlanks[blankIndex].tokenIndex = tokenIndex;
                }
              } else {
                console.error('❌ Cannot find tokenIndex for blank - this blank will be skipped:', blank);
                return null;
              }
            } else {
              // Validate that tokenIndex still matches current tokenization
              const matchingToken = currentTokens.find(t => t.tokenIndex === tokenIndex);
              if (!matchingToken) {
                console.error('❌ ERROR: tokenIndex does not match current tokenization!', {
                  blank,
                  tokenIndex,
                  currentTokensCount: currentTokens.length
                });
                // Try to find by (start, text)
                const matchingTokenByPos = currentTokens.find(t => 
                  t.start === blank.start && 
                  t.text === blank.text && 
                  t.tokenIndex !== null
                );
                if (matchingTokenByPos) {
                  console.warn('⚠ Reconstructing tokenIndex due to mismatch:', {
                    oldTokenIndex: tokenIndex,
                    newTokenIndex: matchingTokenByPos.tokenIndex,
                    blank
                  });
                  tokenIndex = matchingTokenByPos.tokenIndex;
                  const blankIndex = selectedBlanks.findIndex(b => b.start === blank.start && b.text === blank.text);
                  if (blankIndex >= 0) {
                    selectedBlanks[blankIndex].tokenIndex = tokenIndex;
                  }
                } else {
                  console.error('❌ Cannot find matching token - blank will be skipped:', blank);
                  return null;
                }
              } else if (matchingToken.text !== blank.text || matchingToken.start !== blank.start) {
                console.warn('⚠ WARNING: tokenIndex matches but text/start differs:', {
                  blank,
                  token: matchingToken
                });
              }
            }
            
            // Only include blanks with valid tokenIndex
            if (tokenIndex === null || tokenIndex === undefined) {
              return null;
            }
            
            return {
              token_index: tokenIndex,
              word_index: blank.wordIndex,
              text: blank.text,
              start: blank.start,
              length: blank.length,
              assigned: slotAssignments[tokenIndex] || blank.assigned || ''
            };
          }).filter(blank => blank !== null && blank.token_index !== null && blank.token_index !== undefined);
          
          // Log what's being sent
          console.log('📤 Submitting blanks:', enriched.length, 'blanks');
          console.log('📤 Blanks data:', enriched.map(b => ({
            token_index: b.token_index,
            word_index: b.word_index,
            text: b.text,
            start: b.start
          })));
          
          blanksField.value = JSON.stringify(enriched);
          updateSubmitButton();
        }
        function renderPreview() {
          if (!previewCode) {
            return;
          }
          previewCode.innerHTML = '';
          if (!tokens.length) {
            return;
          }
          const frag = document.createDocumentFragment();
          const blankMap = new Map(selectedBlanks.map(blank => [blank.tokenIndex, blank]));
          tokens.forEach(token => {
            if (token.isWhitespace) {
              frag.appendChild(document.createTextNode(token.text));
              return;
            }
            const blankInfo = blankMap.get(token.tokenIndex);
            if (blankInfo) {
              const slot = document.createElement('span');
              slot.className = 'code-challenge-slot';
              slot.dataset.blankIndex = token.tokenIndex;
              const assigned = slotAssignments[token.tokenIndex] || blankInfo.assigned;
              slot.textContent = assigned || '______';
              slot.addEventListener('dragover', event => event.preventDefault());
              slot.addEventListener('drop', event => {
                event.preventDefault();
                const draggedWord = event.dataTransfer.getData('text/plain');
                const index = Number(slot.dataset.blankIndex);
                if (!draggedWord || Number.isNaN(index)) {
                  return;
                }
                slotAssignments[index] = draggedWord;
                slot.textContent = draggedWord;
                slot.classList.add('code-challenge-slot-filled');
                const targetBlank = selectedBlanks.find(blank => blank.tokenIndex === index);
                if (targetBlank) {
                  targetBlank.assigned = draggedWord;
                }
                updateHiddenField();
              });
              frag.appendChild(slot);
            } else {
              const span = document.createElement('span');
              span.textContent = token.text;
              frag.appendChild(span);
            }
          });
          previewCode.appendChild(frag);
        }
        function buildWordBank() {
          if (!wordBank) {
            return;
          }
          wordBank.innerHTML = '';
          selectedBlanks.forEach(blank => {
            const chip = document.createElement('button');
            chip.type = 'button';
            chip.className = 'word-chip';
            chip.textContent = blank.text;
            chip.draggable = true;
            chip.addEventListener('dragstart', event => {
              event.dataTransfer.setData('text/plain', blank.text);
            });
            wordBank.appendChild(chip);
          });
        }
        function resetGame() {
          slotAssignments = {};
          selectedBlanks.forEach(blank => {
            blank.assigned = '';
          });
          updateHiddenField();
          renderPreview();
          feedbackEl.textContent = '';
        }
        function checkAnswers() {
          if (!selectedBlanks.length) {
            feedbackEl.textContent = 'Select at least one blank before checking.';
            feedbackEl.classList.remove('text-green-500');
            feedbackEl.classList.add('text-red-500');
            return;
          }
          const missing = selectedBlanks.some(blank => {
            const assigned = slotAssignments[blank.tokenIndex];
            return !assigned;
          });
          if (missing) {
            feedbackEl.textContent = 'Fill every blank before checking.';
            feedbackEl.classList.remove('text-green-500');
            feedbackEl.classList.add('text-red-500');
            return;
          }
          const incorrect = selectedBlanks.filter(blank => {
            const assigned = slotAssignments[blank.tokenIndex];
            return assigned !== blank.text;
          });
          if (!incorrect.length) {
            feedbackEl.textContent = 'All blanks filled correctly!';
            feedbackEl.classList.remove('text-red-500');
            feedbackEl.classList.add('text-green-500');
          } else {
            feedbackEl.textContent = 'Some answers are incorrect. Try again.';
            feedbackEl.classList.remove('text-green-500');
            feedbackEl.classList.add('text-red-500');
          }

          // Keep student preview blank after checking (instructor testing should not leave words filled).
          slotAssignments = {};
          selectedBlanks.forEach(blank => {
            blank.assigned = '';
          });
          updateHiddenField();
          renderPreview();
          buildWordBank();
        }
        function initialize() {
          tokens = tokenizeCode(codeInput.value || '');
          // Map normalized initial blanks to match current token structure
          selectedBlanks = normalizedInitial.map(blank => {
            // If we have tokenIndex, use it
            if (blank.tokenIndex !== undefined && blank.tokenIndex !== null) {
              return blank;
            }
            // Legacy support: try to find token by (start, text) - most reliable
            // Do NOT use wordIndex as it's not unique for repeated words
            const matchingToken = tokens.find(t => 
              t.text === blank.text && 
              t.start === blank.start &&
              t.tokenIndex !== null
            );
            if (matchingToken && matchingToken.tokenIndex !== null) {
              console.log('Reconstructed tokenIndex for loaded blank:', { 
                blank, 
                tokenIndex: matchingToken.tokenIndex,
                token: matchingToken 
              });
              return {
                ...blank,
                tokenIndex: matchingToken.tokenIndex,
                wordIndex: matchingToken.wordIndex // Also update wordIndex to match current tokenization
              };
            }
            console.warn('Could not reconstruct tokenIndex for blank:', blank);
            return blank;
          }).filter(blank => {
            // Only keep blanks with valid tokenIndex
            const hasTokenIndex = blank.tokenIndex !== undefined && blank.tokenIndex !== null;
            if (!hasTokenIndex) {
              console.warn('Filtering out blank without tokenIndex:', blank);
            }
            return hasTokenIndex;
          });
          slotAssignments = normalizedInitial.reduce((acc, blank) => {
            const tokenIdx = blank.tokenIndex !== undefined ? blank.tokenIndex : blank.wordIndex;
            if (blank.assigned && tokenIdx !== undefined && tokenIdx !== null) {
              acc[tokenIdx] = blank.assigned;
            }
            return acc;
          }, {});
          updateHiddenField();
          renderTokens();
          renderPreview();
          buildWordBank();
          renderLineStructure();
          updateSubmitButton();
        }
        function updateSubmitButton() {
          const submitBtn = document.querySelector('#code-challenge-form button[type="submit"]');
          const hasBlanks = selectedBlanks.length > 0;
          
          if (submitBtn) {
            if (!hasBlanks) {
              submitBtn.disabled = true;
              submitBtn.title = 'Please select at least one word in Step 2 before saving';
              submitBtn.style.opacity = '0.5';
              submitBtn.style.cursor = 'not-allowed';
            } else {
              submitBtn.disabled = false;
              submitBtn.title = '';
              submitBtn.style.opacity = '1';
              submitBtn.style.cursor = 'pointer';
            }
          }
        }

        codeInput.addEventListener('input', () => {
          tokens = tokenizeCode(codeInput.value || '');
          selectedBlanks = [];
          slotAssignments = {};
          updateHiddenField();
          renderTokens();
          renderPreview();
          buildWordBank();
        });
        resetBtn?.addEventListener('click', () => resetGame());
        checkBtn?.addEventListener('click', () => checkAnswers());
        
        // Add form submission validation
        const form = document.getElementById('code-challenge-form');
        if (form) {
          form.addEventListener('submit', function(e) {
            if (selectedBlanks.length === 0) {
              e.preventDefault();
              alert('Please select at least one word to turn into a blank in Step 2 before saving the challenge.');
              return false;
            }
            try {
              const blanksValue = blanksField.value || '[]';
              const parsed = JSON.parse(blanksValue);
              if (!Array.isArray(parsed) || parsed.length === 0) {
                e.preventDefault();
                alert('Please select at least one word to turn into a blank in Step 2 before saving the challenge.');
                return false;
              }
              // Debug: Log what's being sent
              console.log('📤 FORM SUBMISSION: Submitting blanks:', parsed.length, 'blanks');
              console.log('📤 FORM SUBMISSION: Blanks data:', parsed.map(b => ({
                token_index: b.token_index,
                word_index: b.word_index,
                text: b.text,
                start: b.start,
                length: b.length
              })));
              // Verify all blanks have token_index
              const missingTokenIndex = parsed.filter(b => b.token_index === undefined || b.token_index === null);
              if (missingTokenIndex.length > 0) {
                console.error('❌ ERROR: Some blanks are missing token_index:', missingTokenIndex);
                console.error('❌ This will cause the backend to reject these blanks!');
              } else {
                console.log('✓ All blanks have token_index');
              }
              
              // Verify token_index values are unique
              const tokenIndices = parsed.map(b => b.token_index).filter(idx => idx !== null && idx !== undefined);
              const uniqueIndices = new Set(tokenIndices);
              if (tokenIndices.length !== uniqueIndices.size) {
                console.error('❌ ERROR: Duplicate token_index values found!', {
                  total: tokenIndices.length,
                  unique: uniqueIndices.size,
                  duplicates: tokenIndices.filter((idx, i) => tokenIndices.indexOf(idx) !== i)
                });
              } else {
                console.log('✓ All token_index values are unique');
              }
            } catch (err) {
              e.preventDefault();
              alert('Please select at least one word to turn into a blank in Step 2 before saving the challenge.');
              return false;
            }
          });
        }
        
        initialize();

        window.resetCodeChallengeForm = function() {
          const challengeIdInput = document.getElementById('code-challenge-form').querySelector('input[name="challenge_id"]');
          const titleInput = document.getElementById('code-challenge-form').querySelector('input[name="challenge_title"]');
          const pointsInput = document.getElementById('code-challenge-form').querySelector('input[name="challenge_points"]');
          const forceNewInput = document.getElementById('code-challenge-force-new');
          if (challengeIdInput) {
            challengeIdInput.value = '';
          }
          codeInput.value = '';
          if (titleInput) {
            titleInput.value = '';
          }
          if (pointsInput) {
            pointsInput.value = '1';
          }
          if (forceNewInput) {
            forceNewInput.value = '1';
          }
          selectedBlanks = [];
          slotAssignments = {};
          updateHiddenField();
          renderTokens();
          renderPreview();
          buildWordBank();
          updateSubmitButton();
        };
      });
