/**
 * Proof Presenter Module - Enhanced Version
 * 
 * A minimalist, keyboard-driven step-by-step math proof presenter
 * with auto-hiding toolbar, presentation tools, settings popup, and goto modal.
 * 
 * Usage:
 *   1. Include this script: <script src="lib/proof_presenter.js"></script>
 *   2. Define proof steps in HTML with class="proof-step"
 *   3. It starts by itself when .proof-step elements exist. Optionally call
 *      ProofPresenter.init({ autoSpeed: 3000 }); a repeated init() only
 *      applies its config and never starts a second presenter.
 *
 * Substitution links: <span data-sub="id"> outside math. Inside math use
 * \class{sub-id}{...}, since MathJax cannot read math that crosses HTML tags.
 *
 * Keyboard Shortcuts (ignored while typing, and with Ctrl/Cmd/Alt except Ctrl/Cmd+Z):
 *   → / Space : Next step
 *   ←         : Previous step
 *   R         : Reset proof
 *   A         : Toggle auto-play
 *   G         : Go to step modal
 *   T         : Toggle toolbar visibility
 *   L         : Laser pointer
 *   O         : Spotlight
 *   D         : Draw mode
 *   M         : Highlighter (glow on light pages, translucent on dark pages)
 *   Ctrl+Z    : Undo last drawing
 *   Esc       : Clear all drawings / exit tools / close modals
 *   H         : Toggle help (when no tool is active)
 *
 * Drawings scroll with the page. Printing shows every step without the tools.
 */

(function () {
    'use strict';
    if (window.ProofPresenter) return; // Script included twice: keep the first copy.

    // ========== STYLES ==========
    const styles = `
        /* Proof Presenter Core Styles */
        .proof-container {
            width: 90%;
            max-width: 900px;
            margin: 0 auto;
            padding: 30px;
            min-height: 80vh;
        }

        .proof-step {
            opacity: 0;
            transform: translateY(15px);
            transition: opacity 0.5s ease-out, transform 0.5s ease-out;
            margin-bottom: 20px;
            padding: 12px 16px;
            border-radius: 8px;
            font-size: 1.15em;
            line-height: 1.8;
            pointer-events: none;
        }

        .proof-step.visible {
            opacity: 1;
            transform: translateY(0);
            pointer-events: auto;
        }

        .proof-step.current {
            background: rgba(255, 255, 255, 0.08);
            border-left: 3px solid rgba(122, 162, 255, 0.6);
        }

        /* Substitution highlighting */
        [data-sub] {
            transition: all 0.3s ease;
        }

        [data-sub].sub-highlight {
            background: rgba(122, 162, 255, 0.2);
            border: 1px solid rgba(122, 162, 255, 0.5);
            border-radius: 4px;
            padding: 1px 4px;
            margin: 0 1px;
        }

        /* \\class{sub-<id>}{...} inside math: no padding, so the formula keeps its layout */
        .sub-highlight:not([data-sub]) {
            background: rgba(122, 162, 255, 0.2);
            border-radius: 4px;
            box-shadow: 0 0 0 1px rgba(122, 162, 255, 0.5);
        }

        .sub-pulse {
            animation: subPulse 0.8s ease-out;
        }

        @keyframes subPulse {
            0% { background: rgba(122, 162, 255, 0.5); }
            100% { background: rgba(122, 162, 255, 0.2); }
        }

        /* Proof Toolbar */
        .proof-toolbar {
            position: fixed;
            bottom: 25px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(31, 41, 55, 0.95);
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            padding: 10px 18px;
            border-radius: 50px;
            display: flex;
            align-items: center;
            gap: 8px;
            z-index: 10001;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
            transition: opacity 0.3s ease, transform 0.3s ease;
            opacity: 0;
            pointer-events: none;
            font-family: 'Segoe UI', system-ui, sans-serif;
        }

        .proof-toolbar.visible {
            opacity: 1;
            pointer-events: auto;
        }

        .proof-toolbar.hidden-toggle {
            opacity: 0 !important;
            pointer-events: none !important;
            transform: translateX(-50%) translateY(20px);
        }

        .proof-toolbar.dragging {
            transition: none;
            cursor: grabbing;
        }

        .proof-drag-handle {
            cursor: grab;
            padding: 4px 6px;
            color: #9ca3af;
            font-size: 0.9rem;
            user-select: none;
        }

        .proof-drag-handle:hover { color: #e5e7eb; }
        .proof-drag-handle:active { cursor: grabbing; }

        .proof-toolbar button {
            background: transparent;
            border: none;
            color: #e5e7eb;
            padding: 8px 12px;
            border-radius: 6px;
            cursor: pointer;
            font-size: 0.85rem;
            font-weight: 500;
            transition: all 0.2s;
            display: flex;
            align-items: center;
            gap: 5px;
            white-space: nowrap;
        }

        .proof-toolbar button:hover {
            background: rgba(255, 255, 255, 0.1);
            color: white;
        }

        .proof-toolbar button.active {
            background: rgba(59, 130, 246, 0.5);
            color: white;
        }

        .proof-toolbar button:disabled {
            opacity: 0.4;
            cursor: not-allowed;
        }

        .proof-toolbar .separator {
            width: 1px;
            height: 22px;
            background: rgba(255, 255, 255, 0.2);
            margin: 0 4px;
        }

        .proof-progress {
            color: #9ca3af;
            font-size: 0.8rem;
            padding: 0 8px;
            min-width: 60px;
            text-align: center;
            cursor: pointer;
            transition: color 0.2s;
        }

        .proof-progress:hover {
            color: #e5e7eb;
        }

        /* Settings Popup */
        .proof-settings-popup {
            position: absolute;
            bottom: 100%;
            left: 50%;
            transform: translateX(-50%);
            background: #1f2937;
            padding: 16px;
            border-radius: 12px;
            box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.3);
            width: 240px;
            display: none;
            flex-direction: column;
            gap: 12px;
            margin-bottom: 12px;
            border: 1px solid rgba(255, 255, 255, 0.1);
            color: #e5e7eb;
        }

        .proof-settings-popup.show { display: flex; }

        .proof-setting-group { 
            display: none; 
            flex-direction: column; 
            gap: 10px; 
        }
        .proof-setting-group.active { display: flex; }

        .proof-setting-label {
            font-size: 0.7rem;
            font-weight: 600;
            color: #9ca3af;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }

        .proof-color-options { 
            display: flex; 
            gap: 8px; 
            flex-wrap: wrap;
        }

        .proof-color-opt {
            width: 24px;
            height: 24px;
            border-radius: 50%;
            cursor: pointer;
            border: 2px solid transparent;
            transition: transform 0.2s, border-color 0.2s;
        }

        .proof-color-opt:hover { transform: scale(1.15); }
        .proof-color-opt.selected { border-color: white; }

        .proof-settings-popup input[type=range] {
            width: 100%;
            accent-color: #3b82f6;
        }

        .proof-size-value {
            font-size: 0.75rem;
            color: #9ca3af;
            text-align: right;
        }

        /* Speed Control */
        .proof-speed-group {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }

        .proof-speed-display {
            font-size: 0.85rem;
            color: #e5e7eb;
            text-align: center;
        }

        /* Go To Step Modal */
        .proof-goto-modal {
            position: fixed;
            inset: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            background: rgba(0, 0, 0, 0.6);
            z-index: 10010;
            opacity: 0;
            pointer-events: none;
            transition: opacity 0.2s ease;
            backdrop-filter: blur(4px);
            -webkit-backdrop-filter: blur(4px);
        }

        .proof-goto-modal.show {
            opacity: 1;
            pointer-events: auto;
        }

        .proof-goto-content {
            background: #1f2937;
            padding: 30px 40px;
            border-radius: 12px;
            box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.3);
            min-width: 300px;
            text-align: center;
            color: #e5e7eb;
        }

        .proof-goto-content h3 {
            font-size: 1.2rem;
            font-weight: 600;
            margin: 0 0 20px 0;
        }

        .proof-goto-input {
            width: 100%;
            padding: 12px 16px;
            font-size: 1.1rem;
            border: 2px solid rgba(255, 255, 255, 0.2);
            border-radius: 8px;
            text-align: center;
            background: rgba(255, 255, 255, 0.05);
            color: #e5e7eb;
            transition: border-color 0.2s ease;
            margin-bottom: 8px;
        }

        .proof-goto-input:focus {
            outline: none;
            border-color: #3b82f6;
        }

        .proof-goto-hint {
            font-size: 0.85rem;
            color: #9ca3af;
            margin-bottom: 20px;
        }

        .proof-goto-buttons {
            display: flex;
            gap: 10px;
            justify-content: center;
        }

        .proof-goto-btn {
            padding: 10px 24px;
            border: none;
            border-radius: 8px;
            font-size: 0.95rem;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s ease;
        }

        .proof-goto-btn-primary {
            background: #3b82f6;
            color: white;
        }

        .proof-goto-btn-primary:hover {
            background: #2563eb;
        }

        .proof-goto-btn-secondary {
            background: rgba(255, 255, 255, 0.1);
            color: #e5e7eb;
        }

        .proof-goto-btn-secondary:hover {
            background: rgba(255, 255, 255, 0.2);
        }

        /* Canvas overlays */
        .proof-canvas {
            position: fixed;
            inset: 0;
            z-index: 9998;
            pointer-events: none;
            mix-blend-mode: multiply;
        }

        /* Multiply turns ink near-black on dark pages */
        .proof-canvas.on-dark {
            mix-blend-mode: normal;
        }

        .proof-canvas.active {
            pointer-events: auto;
            cursor: crosshair;
        }

        /* Laser pointer */
        .proof-laser {
            position: fixed;
            border-radius: 50%;
            pointer-events: none;
            z-index: 10000;
            display: none;
        }

        /* Spotlight overlay */
        .proof-spotlight {
            position: fixed;
            inset: 0;
            pointer-events: none;
            z-index: 9999;
            display: none;
        }

        /* Hide cursor when using laser/spotlight */
        body.proof-cursor-none { cursor: none !important; }
        body.proof-cursor-crosshair { cursor: crosshair !important; }

        /* Help tooltip */
        .proof-help {
            position: fixed;
            bottom: 90px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(31, 41, 55, 0.95);
            color: #e5e7eb;
            padding: 18px 24px;
            border-radius: 12px;
            font-size: 0.85rem;
            z-index: 10002;
            opacity: 0;
            pointer-events: none;
            transition: opacity 0.3s;
            max-width: 450px;
            line-height: 1.6;
            border: 1px solid rgba(255, 255, 255, 0.1);
        }

        .proof-help.visible {
            opacity: 1;
            pointer-events: auto;
        }

        .proof-help kbd {
            display: inline-block;
            padding: 2px 6px;
            background: rgba(255, 255, 255, 0.15);
            border-radius: 4px;
            margin: 0 2px;
            font-family: monospace;
            font-weight: 600;
        }

        .proof-help-section {
            margin-bottom: 8px;
        }

        .proof-help-section:last-child {
            margin-bottom: 0;
        }

        .proof-help-title {
            font-weight: 600;
            margin-bottom: 4px;
            color: #9ca3af;
            font-size: 0.75rem;
            text-transform: uppercase;
        }

        /* Toolbar hidden indicator */
        .proof-toolbar-hint {
            position: fixed;
            bottom: 20px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(0, 0, 0, 0.6);
            color: #9ca3af;
            padding: 6px 12px;
            border-radius: 999px;
            font-size: 0.75rem;
            z-index: 9000;
            opacity: 0;
            pointer-events: none;
            transition: opacity 0.3s;
        }

        .proof-toolbar-hint.visible {
            opacity: 1;
        }

        /* Print the whole proof, without the presenter's tools */
        @media print {
            .proof-step {
                opacity: 1 !important;
                transform: none !important;
                transition: none !important;
                break-inside: avoid;
            }

            .proof-step.current {
                background: none;
                border-left-color: transparent;
            }

            .proof-toolbar, .proof-toolbar-hint, .proof-help, .proof-goto-modal,
            .proof-canvas, .proof-laser, .proof-spotlight {
                display: none !important;
            }
        }
    `;

    // ========== HTML TEMPLATE ==========
    const toolbarHTML = `
        <div class="proof-toolbar" id="proofToolbar">
            <div class="proof-drag-handle" id="proofDragHandle">⋮⋮</div>
            <button id="proofBtnPrev" title="Previous (←)">←</button>
            <button id="proofBtnNext" title="Next (→)">→</button>
            <span class="proof-progress" id="proofProgress" title="Go to step (G)">0 / 0</span>
            <div class="separator"></div>
            <button id="proofBtnAuto" title="Auto-play (A)">▶</button>
            <button id="proofBtnReset" title="Reset (R)">↺</button>
            <div class="separator"></div>
            <button id="proofBtnLaser" title="Laser (L)">🔴</button>
            <button id="proofBtnSpotlight" title="Spotlight (O)">💡</button>
            <button id="proofBtnDraw" title="Draw (D)">✏️</button>
            <button id="proofBtnHighlight" title="Highlight (M)">🖍</button>
            <button id="proofBtnSettings" title="Settings">⚙️</button>
            <div class="separator"></div>
            <button id="proofBtnUndo" title="Undo (Ctrl+Z)">↩️</button>
            <button id="proofBtnClear" title="Clear (Esc)">🗑</button>
            <button id="proofBtnToggle" title="Toggle toolbar (T)">👁</button>

            <div class="proof-settings-popup" id="proofSettingsPopup">
                <div id="proofLaserSettings" class="proof-setting-group">
                    <div class="proof-setting-label">Laser Size</div>
                    <input type="range" min="10" max="50" value="20" id="proofLaserSize">
                    <div class="proof-size-value" id="proofLaserSizeValue">20px</div>
                    <div class="proof-setting-label" style="margin-top:8px">Laser Color</div>
                    <div class="proof-color-options" id="proofLaserColors">
                        <div class="proof-color-opt selected" style="background:#ef4444" data-color="#ef4444"></div>
                        <div class="proof-color-opt" style="background:#3b82f6" data-color="#3b82f6"></div>
                        <div class="proof-color-opt" style="background:#22c55e" data-color="#22c55e"></div>
                        <div class="proof-color-opt" style="background:#f59e0b" data-color="#f59e0b"></div>
                    </div>
                </div>
                <div id="proofSpotlightSettings" class="proof-setting-group">
                    <div class="proof-setting-label">Spotlight Size</div>
                    <input type="range" min="80" max="400" value="200" id="proofSpotlightSize">
                    <div class="proof-size-value" id="proofSpotlightSizeValue">200px</div>
                </div>
                <div id="proofDrawSettings" class="proof-setting-group">
                    <div class="proof-setting-label">Pen Size</div>
                    <input type="range" min="2" max="20" value="3" id="proofDrawSize">
                    <div class="proof-size-value" id="proofDrawSizeValue">3px</div>
                    <div class="proof-setting-label" style="margin-top:8px">Pen Color</div>
                    <div class="proof-color-options" id="proofDrawColors">
                        <div class="proof-color-opt selected" style="background:#ef4444" data-color="#ef4444"></div>
                        <div class="proof-color-opt" style="background:#3b82f6" data-color="#3b82f6"></div>
                        <div class="proof-color-opt" style="background:#22c55e" data-color="#22c55e"></div>
                        <div class="proof-color-opt" style="background:#f59e0b" data-color="#f59e0b"></div>
                        <div class="proof-color-opt" style="background:#ffffff; border:1px solid #666" data-color="#ffffff"></div>
                    </div>
                </div>
                <div id="proofHighlightSettings" class="proof-setting-group">
                    <div class="proof-setting-label">Highlighter Size</div>
                    <input type="range" min="4" max="20" value="8" id="proofHighlightSize">
                    <div class="proof-size-value" id="proofHighlightSizeValue">8px</div>
                    <div class="proof-setting-label" style="margin-top:8px">Highlighter Color</div>
                    <div class="proof-color-options" id="proofHighlightColors">
                        <div class="proof-color-opt selected" style="background:#fde047" data-color="#fde047"></div>
                        <div class="proof-color-opt" style="background:#86efac" data-color="#86efac"></div>
                        <div class="proof-color-opt" style="background:#93c5fd" data-color="#93c5fd"></div>
                        <div class="proof-color-opt" style="background:#fca5a5" data-color="#fca5a5"></div>
                        <div class="proof-color-opt" style="background:#ffffff; border:1px solid #666" data-color="#ffffff"></div>
                    </div>
                </div>
                <div id="proofSpeedSettings" class="proof-setting-group">
                    <div class="proof-setting-label">Auto-play Speed</div>
                    <input type="range" min="500" max="5000" step="100" value="2500" id="proofSpeedSlider">
                    <div class="proof-speed-display" id="proofSpeedDisplay">2.5s per step</div>
                </div>
            </div>
        </div>

        <canvas class="proof-canvas" id="proofCanvas"></canvas>
        <div class="proof-laser" id="proofLaser"></div>
        <div class="proof-spotlight" id="proofSpotlight"></div>

        <div class="proof-toolbar-hint" id="proofToolbarHint">Press <kbd>T</kbd> to show toolbar</div>

        <div class="proof-goto-modal" id="proofGotoModal">
            <div class="proof-goto-content">
                <h3>Go to Step</h3>
                <input type="number" class="proof-goto-input" id="proofGotoInput" min="1" placeholder="Step number">
                <div class="proof-goto-hint" id="proofGotoHint">Enter a step between 1 and --</div>
                <div class="proof-goto-buttons">
                    <button class="proof-goto-btn proof-goto-btn-secondary" id="proofGotoCancel">Cancel</button>
                    <button class="proof-goto-btn proof-goto-btn-primary" id="proofGotoGo">Go</button>
                </div>
            </div>
        </div>

        <div class="proof-help" id="proofHelp">
            <div class="proof-help-section">
                <div class="proof-help-title">Navigation</div>
                <kbd>→</kbd> <kbd>Space</kbd> Next &nbsp;
                <kbd>←</kbd> Prev &nbsp;
                <kbd>A</kbd> Auto &nbsp;
                <kbd>R</kbd> Reset &nbsp;
                <kbd>G</kbd> Go to
            </div>
            <div class="proof-help-section">
                <div class="proof-help-title">Tools</div>
                <kbd>L</kbd> Laser &nbsp;
                <kbd>O</kbd> Spotlight &nbsp;
                <kbd>D</kbd> Draw &nbsp;
                <kbd>M</kbd> Highlight<br>
                <kbd>Ctrl+Z</kbd> Undo &nbsp;
                <kbd>Esc</kbd> Clear/Exit
            </div>
            <div class="proof-help-section">
                <div class="proof-help-title">Display</div>
                <kbd>T</kbd> Toggle toolbar &nbsp;
                <kbd>H</kbd> This help
            </div>
        </div>
    `;

    // ========== PROOF PRESENTER ==========
    const ProofPresenter = {
        state: {
            currentStep: 0,
            steps: [],
            autoInterval: null,
            autoSpeed: 2500,
            toolbarTimeout: null,
            toolbarHidden: false,
            activeTool: null,
            isDrawing: false,
            drawHistory: [],   // strokes in page coordinates, so ink scrolls with the proof
            currentPath: [],
            inkOnDark: false,
            isDragging: false,
            toolbarPosition: { x: null, y: null },
            settingsOpen: false,
            gotoModalOpen: false,
            settings: {
                laser: { size: 20, color: '#ef4444' },
                spotlight: { size: 200 },
                draw: { size: 3, color: '#ef4444' },
                highlight: { size: 8, color: '#fde047' }  // Solid color for glow underline
            }
        },

        els: {},

        init: function (config = {}) {
            // Merge config
            Object.assign(this.state, config);

            // Auto-start and a page's own init() may both run: start only once.
            if (this.initialized) {
                this.updateSpeed(this.state.autoSpeed);
                return this;
            }
            this.initialized = true;

            // Inject styles first in <head>, so the page's own CSS wins
            const styleEl = document.createElement('style');
            styleEl.id = 'proof-presenter-styles';
            styleEl.textContent = styles;
            document.head.prepend(styleEl);

            // Inject toolbar HTML
            const container = document.createElement('div');
            container.innerHTML = toolbarHTML;
            while (container.firstChild) {
                document.body.appendChild(container.firstChild);
            }

            // Cache elements
            this.els = {
                toolbar: document.getElementById('proofToolbar'),
                dragHandle: document.getElementById('proofDragHandle'),
                btnPrev: document.getElementById('proofBtnPrev'),
                btnNext: document.getElementById('proofBtnNext'),
                btnAuto: document.getElementById('proofBtnAuto'),
                btnReset: document.getElementById('proofBtnReset'),
                btnLaser: document.getElementById('proofBtnLaser'),
                btnSpotlight: document.getElementById('proofBtnSpotlight'),
                btnDraw: document.getElementById('proofBtnDraw'),
                btnHighlight: document.getElementById('proofBtnHighlight'),
                btnSettings: document.getElementById('proofBtnSettings'),
                btnUndo: document.getElementById('proofBtnUndo'),
                btnClear: document.getElementById('proofBtnClear'),
                btnToggle: document.getElementById('proofBtnToggle'),
                progress: document.getElementById('proofProgress'),
                settingsPopup: document.getElementById('proofSettingsPopup'),
                canvas: document.getElementById('proofCanvas'),
                laser: document.getElementById('proofLaser'),
                spotlight: document.getElementById('proofSpotlight'),
                help: document.getElementById('proofHelp'),
                toolbarHint: document.getElementById('proofToolbarHint'),
                gotoModal: document.getElementById('proofGotoModal'),
                gotoInput: document.getElementById('proofGotoInput'),
                gotoHint: document.getElementById('proofGotoHint'),
                gotoGo: document.getElementById('proofGotoGo'),
                gotoCancel: document.getElementById('proofGotoCancel'),
                ctx: document.getElementById('proofCanvas').getContext('2d'),
                // Size value displays
                laserSizeValue: document.getElementById('proofLaserSizeValue'),
                spotlightSizeValue: document.getElementById('proofSpotlightSizeValue'),
                drawSizeValue: document.getElementById('proofDrawSizeValue'),
                highlightSizeValue: document.getElementById('proofHighlightSizeValue'),
                speedDisplay: document.getElementById('proofSpeedDisplay'),
                // Settings inputs
                laserSize: document.getElementById('proofLaserSize'),
                spotlightSize: document.getElementById('proofSpotlightSize'),
                drawSize: document.getElementById('proofDrawSize'),
                highlightSize: document.getElementById('proofHighlightSize'),
                speedSlider: document.getElementById('proofSpeedSlider')
            };

            // Get all proof steps
            this.state.steps = Array.from(document.querySelectorAll('.proof-step'));

            // Initialize
            this.resizeCanvas();
            this.bindEvents();
            this.updateSpeed(this.state.autoSpeed);
            this.updateUI();
            this.showToolbar();

            // Show help briefly on start
            this.els.help.classList.add('visible');
            setTimeout(() => this.els.help.classList.remove('visible'), 4000);

            console.log('ProofPresenter initialized with', this.state.steps.length, 'steps');
            return this;
        },

        // ===== NAVIGATION =====
        nextStep: function () {
            if (this.state.currentStep < this.state.steps.length) {
                const step = this.state.steps[this.state.currentStep];
                step.classList.add('visible');

                // Remove 'current' from previous
                this.state.steps.forEach((s, i) => {
                    s.classList.remove('current');
                    if (i === this.state.currentStep) s.classList.add('current');
                });

                // Handle substitution highlighting
                this.highlightSubstitutions(step);

                this.state.currentStep++;
                this.updateUI();

                // Scroll step into view
                step.scrollIntoView({ behavior: 'smooth', block: 'center' });
            } else {
                this.stopAuto();
            }
        },

        prevStep: function () {
            if (this.state.currentStep > 0) {
                this.state.currentStep--;
                const step = this.state.steps[this.state.currentStep];
                step.classList.remove('visible', 'current');

                // Update current marker
                if (this.state.currentStep > 0) {
                    this.state.steps[this.state.currentStep - 1].classList.add('current');
                }

                this.updateUI();
            }
        },

        goToStep: function (stepNum) {
            const targetStep = Math.max(0, Math.min(stepNum, this.state.steps.length));

            // Reset all steps
            this.state.steps.forEach(s => s.classList.remove('visible', 'current'));
            this.clearSubstitutions();

            // Show steps up to target
            this.state.currentStep = 0;
            for (let i = 0; i < targetStep; i++) {
                const step = this.state.steps[i];
                step.classList.add('visible');
                if (i === targetStep - 1) {
                    step.classList.add('current');
                }
                this.highlightSubstitutions(step);
                this.state.currentStep++;
            }

            this.updateUI();

            // Scroll to current step
            if (targetStep > 0) {
                this.state.steps[targetStep - 1].scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        },

        reset: function () {
            this.stopAuto();
            this.state.currentStep = 0;
            this.state.steps.forEach(s => s.classList.remove('visible', 'current'));
            this.clearSubstitutions();
            this.updateUI();
            window.scrollTo({ top: 0, behavior: 'smooth' });
        },

        toggleAuto: function () {
            if (this.state.autoInterval) {
                this.stopAuto();
            } else {
                this.startAuto();
            }
        },

        startAuto: function () {
            this.els.btnAuto.textContent = '⏸';
            this.els.btnAuto.classList.add('active');

            if (this.state.currentStep === 0) this.nextStep();

            this.state.autoInterval = setInterval(() => {
                if (this.state.currentStep >= this.state.steps.length) {
                    this.stopAuto();
                } else {
                    this.nextStep();
                }
            }, this.state.autoSpeed);
        },

        stopAuto: function () {
            if (this.state.autoInterval) {
                clearInterval(this.state.autoInterval);
                this.state.autoInterval = null;
            }
            this.els.btnAuto.textContent = '▶';
            this.els.btnAuto.classList.remove('active');
        },

        updateUI: function () {
            const current = this.state.currentStep;
            const total = this.state.steps.length;

            this.els.progress.textContent = `${current} / ${total}`;
            this.els.btnPrev.disabled = current <= 0;
            this.els.btnNext.disabled = current >= total;
            this.els.gotoHint.textContent = `Enter a step between 1 and ${total}`;
            this.els.gotoInput.max = total;
        },

        // ===== SUBSTITUTION LINKING =====
        // Links are <span data-sub="id"> outside math and \class{sub-id}{...}
        // inside math (MathJax renders the latter as elements with class sub-id).
        highlightSubstitutions: function (step) {
            const ids = new Set();
            step.querySelectorAll('[data-sub]').forEach(sub => ids.add(sub.dataset.sub));
            step.querySelectorAll('mjx-container [class*="sub-"]').forEach(el => el.classList.forEach(name => {
                if (name.startsWith('sub-') && name !== 'sub-highlight' && name !== 'sub-pulse') ids.add(name.slice(4));
            }));
            ids.forEach(subId => {
                const id = CSS.escape(subId);
                // Find all matching substitutions in visible steps
                document.querySelectorAll(`.proof-step.visible [data-sub="${id}"], .proof-step.visible mjx-container .sub-${id}`).forEach(match => {
                    match.classList.add('sub-highlight');
                    // Pulse animation for newly revealed
                    if (match.closest('.proof-step') === step) {
                        match.classList.add('sub-pulse');
                        setTimeout(() => match.classList.remove('sub-pulse'), 800);
                    }
                });
            });
        },

        clearSubstitutions: function () {
            document.querySelectorAll('.proof-step .sub-highlight, .proof-step .sub-pulse')
                .forEach(el => el.classList.remove('sub-highlight', 'sub-pulse'));
        },

        // ===== TOOLBAR VISIBILITY =====
        showToolbar: function () {
            if (this.state.toolbarHidden) return;

            this.els.toolbar.classList.add('visible');
            this.els.toolbarHint.classList.remove('visible');

            clearTimeout(this.state.toolbarTimeout);
            this.state.toolbarTimeout = setTimeout(() => {
                if (!this.state.isDragging && !this.state.activeTool && !this.state.settingsOpen && !this.state.gotoModalOpen) {
                    this.els.toolbar.classList.remove('visible');
                }
            }, 3000);
        },

        toggleToolbar: function () {
            this.state.toolbarHidden = !this.state.toolbarHidden;

            if (this.state.toolbarHidden) {
                this.els.toolbar.classList.add('hidden-toggle');
                this.els.toolbar.classList.remove('visible');
                this.closeSettings();
                // Show hint briefly
                this.els.toolbarHint.classList.add('visible');
                setTimeout(() => this.els.toolbarHint.classList.remove('visible'), 3000);
            } else {
                this.els.toolbar.classList.remove('hidden-toggle');
                this.showToolbar();
            }
        },

        // ===== SETTINGS =====
        toggleSettings: function () {
            this.state.settingsOpen = !this.state.settingsOpen;

            if (this.state.settingsOpen) {
                this.els.settingsPopup.classList.add('show');
                this.els.btnSettings.classList.add('active');
                // Show relevant settings based on active tool
                this.updateSettingsView();
            } else {
                this.closeSettings();
            }
        },

        closeSettings: function () {
            this.state.settingsOpen = false;
            this.els.settingsPopup.classList.remove('show');
            this.els.btnSettings.classList.remove('active');
        },

        updateSettingsView: function () {
            // Hide all setting groups
            document.querySelectorAll('.proof-setting-group').forEach(g => g.classList.remove('active'));

            // Show relevant one based on active tool
            let groupId = 'proofSpeedSettings'; // Default to speed
            if (this.state.activeTool === 'laser') groupId = 'proofLaserSettings';
            else if (this.state.activeTool === 'spotlight') groupId = 'proofSpotlightSettings';
            else if (this.state.activeTool === 'draw') groupId = 'proofDrawSettings';
            else if (this.state.activeTool === 'highlight') groupId = 'proofHighlightSettings';

            document.getElementById(groupId)?.classList.add('active');
        },

        updateSetting: function (tool, prop, value) {
            if (prop === 'color') {
                this.state.settings[tool][prop] = value;
            } else {
                this.state.settings[tool][prop] = parseInt(value);
            }

            // Apply changes immediately
            if (tool === 'laser') {
                this.els.laser.style.width = this.state.settings.laser.size + 'px';
                this.els.laser.style.height = this.state.settings.laser.size + 'px';
                this.els.laser.style.background = this.state.settings.laser.color;
                this.els.laser.style.boxShadow = `0 0 15px ${this.state.settings.laser.color}`;
                this.els.laserSizeValue.textContent = this.state.settings.laser.size + 'px';
            } else if (tool === 'spotlight') {
                this.els.spotlightSizeValue.textContent = this.state.settings.spotlight.size + 'px';
            } else if (tool === 'draw') {
                this.els.drawSizeValue.textContent = this.state.settings.draw.size + 'px';
            } else if (tool === 'highlight') {
                this.els.highlightSizeValue.textContent = this.state.settings.highlight.size + 'px';
            }

            // Update color selection UI
            if (prop === 'color') {
                const colorContainer = document.getElementById(`proof${tool.charAt(0).toUpperCase() + tool.slice(1)}Colors`);
                if (colorContainer) {
                    colorContainer.querySelectorAll('.proof-color-opt').forEach(opt => {
                        opt.classList.toggle('selected', opt.dataset.color === value);
                    });
                }
            }
        },

        updateSpeed: function (value) {
            const ms = parseInt(value, 10);
            if (ms > 0) this.state.autoSpeed = ms;
            this.els.speedSlider.value = this.state.autoSpeed;
            this.els.speedDisplay.textContent = (this.state.autoSpeed / 1000).toFixed(1) + 's per step';

            // Restart auto if running
            if (this.state.autoInterval) {
                this.stopAuto();
                this.startAuto();
            }
        },

        // ===== GO TO MODAL =====
        showGotoModal: function () {
            this.stopAuto();
            this.state.gotoModalOpen = true;
            this.els.gotoModal.classList.add('show');
            this.els.gotoInput.value = this.state.currentStep || 1;
            this.els.gotoInput.focus();
            this.els.gotoInput.select();
        },

        hideGotoModal: function () {
            this.state.gotoModalOpen = false;
            this.els.gotoModal.classList.remove('show');
        },

        executeGoto: function () {
            const stepNum = parseInt(this.els.gotoInput.value);
            if (stepNum >= 1 && stepNum <= this.state.steps.length) {
                this.goToStep(stepNum);
            }
            this.hideGotoModal();
        },

        // ===== PRESENTATION TOOLS =====
        toggleTool: function (tool) {
            // Deactivate current tool
            if (this.state.activeTool === tool) {
                this.deactivateTool();
                return;
            }

            // Deactivate any existing tool first
            this.deactivateTool();

            // Activate new tool
            this.state.activeTool = tool;

            const btnMap = {
                laser: this.els.btnLaser,
                spotlight: this.els.btnSpotlight,
                draw: this.els.btnDraw,
                highlight: this.els.btnHighlight
            };

            if (btnMap[tool]) btnMap[tool].classList.add('active');

            if (tool === 'laser') {
                document.body.classList.add('proof-cursor-none');
                this.els.laser.style.display = 'block';
                this.els.laser.style.width = this.state.settings.laser.size + 'px';
                this.els.laser.style.height = this.state.settings.laser.size + 'px';
                this.els.laser.style.background = this.state.settings.laser.color;
                this.els.laser.style.boxShadow = `0 0 15px ${this.state.settings.laser.color}`;
            } else if (tool === 'spotlight') {
                document.body.classList.add('proof-cursor-none');
                this.els.spotlight.style.display = 'block';
            } else if (tool === 'draw' || tool === 'highlight') {
                document.body.classList.add('proof-cursor-crosshair');
                this.updateInkMode();
                this.els.canvas.classList.add('active');
            }

            // Update settings view if open
            if (this.state.settingsOpen) {
                this.updateSettingsView();
            }

            // Keep toolbar visible while tool is active
            clearTimeout(this.state.toolbarTimeout);
            this.els.toolbar.classList.add('visible');
        },

        deactivateTool: function () {
            this.stopDrawing();
            this.state.activeTool = null;
            document.body.classList.remove('proof-cursor-none', 'proof-cursor-crosshair');
            this.els.laser.style.display = 'none';
            this.els.spotlight.style.display = 'none';
            this.els.canvas.classList.remove('active');

            [this.els.btnLaser, this.els.btnSpotlight, this.els.btnDraw, this.els.btnHighlight]
                .forEach(btn => btn.classList.remove('active'));
        },

        updateToolCursor: function (x, y) {
            if (this.state.activeTool === 'laser') {
                const size = this.state.settings.laser.size;
                this.els.laser.style.left = (x - size / 2) + 'px';
                this.els.laser.style.top = (y - size / 2) + 'px';
            } else if (this.state.activeTool === 'spotlight') {
                const size = this.state.settings.spotlight.size;
                this.els.spotlight.style.background =
                    `radial-gradient(circle ${size}px at ${x}px ${y}px, transparent 0%, transparent 100%, rgba(0, 0, 0, 0.85) ${size}px)`;
            }
        },

        // ===== DRAWING =====
        // Multiply keeps text black under the ink on light pages, but on a dark
        // page it turns all ink near-black. There, ink blends normally and the
        // marker is translucent so the text under it stays readable.
        pageIsDark: function () {
            const own = [this.els.toolbar, this.els.help, this.els.gotoModal];
            const fillOf = el => {
                const style = getComputedStyle(el);
                const color = style.backgroundColor.match(/[\d.]+/g);
                return color && (color[3] === undefined || +color[3] > 0.5)
                    ? color : style.backgroundImage.match(/rgba?\(([^)]+)\)/)?.[1].match(/[\d.]+/g);
            };
            const luminance = el => {
                for (; el; el = el.parentElement) {
                    // The root shows the body's background when it has none of its own
                    const fill = fillOf(el) || (el === document.documentElement && document.body && fillOf(document.body));
                    if (fill) return (0.2126 * fill[0] + 0.7152 * fill[1] + 0.0722 * fill[2]) / 255;
                }
                return 1;
            };
            const points = [[0.5, 0.5], [0.25, 0.25], [0.75, 0.25], [0.25, 0.75], [0.75, 0.75]];
            return points.filter(([x, y]) => {
                // Look past the presenter's own toolbar and popups
                const el = document.elementsFromPoint(innerWidth * x, innerHeight * y)
                    .find(hit => !own.some(ui => ui.contains(hit)));
                return luminance(el) < 0.4;
            }).length > 2;
        },

        updateInkMode: function () {
            const dark = this.pageIsDark();
            if (dark === this.state.inkOnDark) return;
            this.state.inkOnDark = dark;
            this.els.canvas.classList.toggle('on-dark', dark);
            this.redrawCanvas();
        },

        setStrokeStyle: function (tool, color, size) {
            const ctx = this.els.ctx;
            const marker = tool === 'highlight';
            const glow = marker && !this.state.inkOnDark; // underline glow on light pages
            ctx.strokeStyle = color;
            ctx.lineWidth = size;
            ctx.lineCap = 'round';
            ctx.lineJoin = 'round';
            ctx.globalCompositeOperation = 'source-over';
            ctx.globalAlpha = marker && this.state.inkOnDark ? 0.4 : 1;
            ctx.shadowBlur = glow ? 15 : 0;
            ctx.shadowColor = glow ? color : 'transparent';
        },

        // Ink is kept in page coordinates, so it stays on its step when the page scrolls
        pagePoint: function (e) {
            const p = e.touches?.[0] || e;
            return { x: p.clientX + window.scrollX, y: p.clientY + window.scrollY };
        },

        tracePath: function (path) {
            const ctx = this.els.ctx, dx = window.scrollX, dy = window.scrollY;
            ctx.beginPath();
            path.forEach((p, i) => i ? ctx.lineTo(p.x - dx, p.y - dy) : ctx.moveTo(p.x - dx, p.y - dy));
            ctx.stroke();
        },

        currentStroke: function () {
            const tool = this.state.activeTool;
            return {
                path: this.state.currentPath,
                tool: tool,
                color: this.state.settings[tool].color,
                size: this.state.settings[tool].size
            };
        },

        startDrawing: function (e) {
            if (this.state.activeTool !== 'draw' && this.state.activeTool !== 'highlight') return;

            this.state.isDrawing = true;
            this.state.currentPath = [this.pagePoint(e)];
            this.redrawCanvas(); // also leaves the context set up for this stroke
        },

        draw: function (e) {
            if (!this.state.isDrawing) return;

            const p = this.pagePoint(e);
            this.state.currentPath.push(p);
            if (this.state.activeTool === 'highlight') {
                // Stroking a growing translucent or glowing path again would
                // darken its start, so repaint and trace the stroke once.
                this.redrawCanvas();
            } else {
                this.els.ctx.lineTo(p.x - window.scrollX, p.y - window.scrollY);
                this.els.ctx.stroke();
            }
        },

        stopDrawing: function () {
            if (this.state.isDrawing) {
                this.state.drawHistory.push(this.currentStroke());
                this.state.isDrawing = false;
            }
        },

        undoDrawing: function () {
            if (this.state.drawHistory.length > 0) {
                this.state.drawHistory.pop();
                this.redrawCanvas();
            }
        },

        clearDrawing: function () {
            this.state.isDrawing = false;
            this.state.drawHistory = [];
            this.els.ctx.clearRect(0, 0, this.els.canvas.width, this.els.canvas.height);
        },

        // Saved ink plus any stroke in progress, at the current scroll position
        redrawCanvas: function () {
            this.els.ctx.clearRect(0, 0, this.els.canvas.width, this.els.canvas.height);
            const strokes = this.state.isDrawing
                ? this.state.drawHistory.concat([this.currentStroke()])
                : this.state.drawHistory;
            strokes.forEach(stroke => {
                this.setStrokeStyle(stroke.tool, stroke.color, stroke.size);
                this.tracePath(stroke.path);
            });
        },

        resizeCanvas: function () {
            this.els.canvas.width = window.innerWidth;
            this.els.canvas.height = window.innerHeight;
            this.redrawCanvas();
        },

        // ===== DRAG TOOLBAR =====
        startDrag: function (e) {
            e.preventDefault();
            this.state.isDragging = true;
            this.els.toolbar.classList.add('dragging');

            const clientX = e.clientX || e.touches?.[0]?.clientX;
            const clientY = e.clientY || e.touches?.[0]?.clientY;

            this.state.dragStartX = clientX;
            this.state.dragStartY = clientY;

            const rect = this.els.toolbar.getBoundingClientRect();
            this.state.toolbarStartX = rect.left;
            this.state.toolbarStartY = rect.top;
        },

        doDrag: function (e) {
            if (!this.state.isDragging) return;

            const clientX = e.clientX || e.touches?.[0]?.clientX;
            const clientY = e.clientY || e.touches?.[0]?.clientY;

            const deltaX = clientX - this.state.dragStartX;
            const deltaY = clientY - this.state.dragStartY;

            let newX = this.state.toolbarStartX + deltaX;
            let newY = this.state.toolbarStartY + deltaY;

            // Constrain to viewport
            const rect = this.els.toolbar.getBoundingClientRect();
            newX = Math.max(0, Math.min(newX, window.innerWidth - rect.width));
            newY = Math.max(0, Math.min(newY, window.innerHeight - rect.height));

            this.els.toolbar.style.left = newX + 'px';
            this.els.toolbar.style.top = newY + 'px';
            this.els.toolbar.style.bottom = 'auto';
            this.els.toolbar.style.transform = 'none';

            this.state.toolbarPosition = { x: newX, y: newY };
        },

        endDrag: function () {
            if (this.state.isDragging) {
                this.state.isDragging = false;
                this.els.toolbar.classList.remove('dragging');
            }
        },

        // ===== EVENT BINDING =====
        bindEvents: function () {
            const self = this;

            // Window resize
            window.addEventListener('resize', () => self.resizeCanvas());

            // Ink is kept in page coordinates: repaint it as the page scrolls
            window.addEventListener('scroll', () => {
                if (self.state.drawHistory.length || self.state.isDrawing) self.redrawCanvas();
            }, { passive: true });

            // Mouse movement - show toolbar
            document.addEventListener('mousemove', (e) => {
                // Show toolbar when mouse near bottom
                if (window.innerHeight - e.clientY < 120) {
                    self.showToolbar();
                }
                // Update tool cursor
                if (self.state.activeTool) {
                    requestAnimationFrame(() => self.updateToolCursor(e.clientX, e.clientY));
                }
            });

            // Button clicks
            this.els.btnPrev.onclick = () => { self.stopAuto(); self.prevStep(); self.showToolbar(); };
            this.els.btnNext.onclick = () => { self.stopAuto(); self.nextStep(); self.showToolbar(); };
            this.els.btnAuto.onclick = () => { self.toggleAuto(); self.showToolbar(); };
            this.els.btnReset.onclick = () => { self.reset(); self.showToolbar(); };
            this.els.btnLaser.onclick = () => { self.toggleTool('laser'); };
            this.els.btnSpotlight.onclick = () => { self.toggleTool('spotlight'); };
            this.els.btnDraw.onclick = () => { self.toggleTool('draw'); };
            this.els.btnHighlight.onclick = () => { self.toggleTool('highlight'); };
            this.els.btnSettings.onclick = () => { self.toggleSettings(); };
            this.els.btnUndo.onclick = () => { self.undoDrawing(); self.showToolbar(); };
            this.els.btnClear.onclick = () => { self.clearDrawing(); self.deactivateTool(); self.showToolbar(); };
            this.els.btnToggle.onclick = () => { self.toggleToolbar(); };
            this.els.progress.onclick = () => { self.showGotoModal(); };

            // Goto modal
            this.els.gotoGo.onclick = () => self.executeGoto();
            this.els.gotoCancel.onclick = () => self.hideGotoModal();
            this.els.gotoInput.addEventListener('keydown', (e) => {
                if (e.key === 'Enter') self.executeGoto();
                if (e.key === 'Escape') self.hideGotoModal();
            });
            this.els.gotoModal.addEventListener('click', (e) => {
                if (e.target === self.els.gotoModal) self.hideGotoModal();
            });

            // Settings sliders
            this.els.laserSize.oninput = (e) => self.updateSetting('laser', 'size', e.target.value);
            this.els.spotlightSize.oninput = (e) => self.updateSetting('spotlight', 'size', e.target.value);
            this.els.drawSize.oninput = (e) => self.updateSetting('draw', 'size', e.target.value);
            this.els.highlightSize.oninput = (e) => self.updateSetting('highlight', 'size', e.target.value);
            this.els.speedSlider.oninput = (e) => self.updateSpeed(e.target.value);

            // Color options
            document.querySelectorAll('#proofLaserColors .proof-color-opt').forEach(c => {
                c.onclick = () => self.updateSetting('laser', 'color', c.dataset.color);
            });
            document.querySelectorAll('#proofDrawColors .proof-color-opt').forEach(c => {
                c.onclick = () => self.updateSetting('draw', 'color', c.dataset.color);
            });
            document.querySelectorAll('#proofHighlightColors .proof-color-opt').forEach(c => {
                c.onclick = () => self.updateSetting('highlight', 'color', c.dataset.color);
            });

            // Drawing events
            this.els.canvas.addEventListener('mousedown', (e) => self.startDrawing(e));
            this.els.canvas.addEventListener('mousemove', (e) => self.draw(e));
            this.els.canvas.addEventListener('mouseup', () => self.stopDrawing());
            this.els.canvas.addEventListener('mouseout', () => self.stopDrawing());
            this.els.canvas.addEventListener('touchstart', (e) => { e.preventDefault(); self.startDrawing(e); });
            this.els.canvas.addEventListener('touchmove', (e) => { e.preventDefault(); self.draw(e); });
            this.els.canvas.addEventListener('touchend', () => self.stopDrawing());

            // Drag handle
            this.els.dragHandle.addEventListener('mousedown', (e) => self.startDrag(e));
            this.els.dragHandle.addEventListener('touchstart', (e) => self.startDrag(e));
            document.addEventListener('mousemove', (e) => self.doDrag(e));
            document.addEventListener('touchmove', (e) => self.doDrag(e));
            document.addEventListener('mouseup', () => self.endDrag());
            document.addEventListener('touchend', () => self.endDrag());

            // Keyboard shortcuts
            document.addEventListener('keydown', (e) => {
                // Leave typing and browser shortcuts alone (Ctrl/Cmd+Z is undo)
                if (e.target.closest?.('input, textarea, select') || e.target.isContentEditable) return;
                if (e.altKey || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() !== 'z')) return;

                // Handle modals first
                if (self.state.gotoModalOpen && e.key === 'Escape') {
                    self.hideGotoModal();
                    return;
                }

                self.showToolbar();

                switch (e.key) {
                    case 'ArrowRight':
                    case ' ':
                        e.preventDefault();
                        self.stopAuto();
                        self.nextStep();
                        break;
                    case 'ArrowLeft':
                        self.stopAuto();
                        self.prevStep();
                        break;
                    case 'a':
                    case 'A':
                        self.toggleAuto();
                        break;
                    case 'r':
                    case 'R':
                        self.reset();
                        break;
                    case 'g':
                    case 'G':
                        self.showGotoModal();
                        break;
                    case 't':
                    case 'T':
                        self.toggleToolbar();
                        break;
                    case 'l':
                    case 'L':
                        self.toggleTool('laser');
                        break;
                    case 'o':
                    case 'O':
                        self.toggleTool('spotlight');
                        break;
                    case 'd':
                    case 'D':
                        self.toggleTool('draw');
                        break;
                    case 'm':
                    case 'M':
                        self.toggleTool('highlight');
                        break;
                    case 'Escape':
                        self.closeSettings();
                        self.clearDrawing();
                        self.deactivateTool();
                        break;
                    case 'z':
                    case 'Z':
                        if (e.ctrlKey || e.metaKey) {
                            e.preventDefault();
                            self.undoDrawing();
                        }
                        break;
                    case 'h':
                    case 'H':
                        // Only show help if no drawing tool is active (H conflicts with nothing currently)
                        if (!self.state.activeTool) {
                            self.els.help.classList.toggle('visible');
                        }
                        break;
                }
            });

            // Click anywhere to show toolbar (but not on toolbar itself)
            document.addEventListener('click', (e) => {
                if (!self.els.toolbar.contains(e.target) && !self.els.gotoModal.contains(e.target)) {
                    self.showToolbar();
                    // Close settings when clicking outside
                    if (self.state.settingsOpen && !self.els.settingsPopup.contains(e.target)) {
                        self.closeSettings();
                    }
                }
            });
        }
    };

    // Export for use
    window.ProofPresenter = ProofPresenter;

    // Auto-initialize if DOM ready and proof steps exist
    function autoInit() {
        if (document.querySelectorAll('.proof-step').length > 0) {
            ProofPresenter.init();
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', autoInit);
    } else {
        autoInit();
    }
})();
