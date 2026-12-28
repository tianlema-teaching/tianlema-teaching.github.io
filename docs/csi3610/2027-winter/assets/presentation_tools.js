/**
 * Presentation Tools Module - Enhanced Version
 * 
 * Adds laser pointer, spotlight, drawing, and highlighting tools to any HTML page.
 * Features: Draggable toolbar, auto-hide, toggle visibility, help panel.
 * 
 * Keyboard Shortcuts:
 *   L         : Laser pointer
 *   O         : Spotlight
 *   D         : Draw mode
 *   M         : Highlight marker (underline glow, works on dark theme)
 *   T         : Toggle toolbar visibility
 *   H         : Toggle help (when no tool is active)
 *   Ctrl+Z    : Undo last drawing
 *   Esc       : Clear drawings / exit tools
 * 
 * Usage: Include this script - it auto-initializes on DOM ready.
 */

(function () {
    'use strict';

    // Inject CSS
    const styles = `
        /* Presentation Tools CSS - Dark Theme */
        .presentation-toolbar {
            position: fixed;
            bottom: 20px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(31, 41, 55, 0.95);
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            padding: 8px 16px;
            border-radius: 9999px;
            display: flex;
            align-items: center;
            gap: 8px;
            z-index: 10001;
            box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.4);
            transition: opacity 0.3s ease, transform 0.3s ease;
            opacity: 0;
            pointer-events: none;
            font-family: 'Segoe UI', system-ui, sans-serif;
        }
        @media (max-width: 680px) {
            .presentation-toolbar {
                flex-wrap: wrap;
                justify-content: center;
                max-width: calc(100vw - 16px);
                border-radius: 20px;
            }
        }
        .presentation-toolbar.visible {
            opacity: 1;
            pointer-events: auto;
        }
        .presentation-toolbar.dragging {
            transition: none;
            cursor: grabbing;
        }
        .presentation-toolbar.hidden-temp {
            opacity: 0 !important;
            pointer-events: none !important;
        }
        .presentation-toolbar.hidden-toggle {
            opacity: 0 !important;
            pointer-events: none !important;
            transform: translateX(-50%) translateY(20px);
        }
        .pres-drag-handle {
            cursor: grab;
            padding: 4px 6px;
            margin-right: 4px;
            color: #9ca3af;
            font-size: 0.9rem;
            user-select: none;
            display: flex;
            align-items: center;
        }
        .pres-drag-handle:hover { color: #e5e7eb; }
        .pres-drag-handle:active { cursor: grabbing; }
        
        .pres-tool-btn {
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
            gap: 6px;
            white-space: nowrap;
        }
        .pres-tool-btn:hover {
            background: rgba(255, 255, 255, 0.1);
            color: white;
        }
        .pres-tool-btn.active {
            background: rgba(59, 130, 246, 0.5);
            color: white;
        }
        .pres-tool-separator {
            width: 1px;
            height: 20px;
            background: rgba(255, 255, 255, 0.2);
            margin: 0 4px;
        }
        
        /* Settings Popup - Dark Theme */
        .pres-settings-popup {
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
        .pres-settings-popup.show { display: flex; }
        .pres-setting-group { display: none; flex-direction: column; gap: 10px; }
        .pres-setting-group.active { display: flex; }
        .pres-setting-label {
            font-size: 0.7rem;
            font-weight: 600;
            color: #9ca3af;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
        .pres-color-options { display: flex; gap: 8px; flex-wrap: wrap; }
        .pres-color-opt {
            width: 24px;
            height: 24px;
            border-radius: 50%;
            cursor: pointer;
            border: 2px solid transparent;
            transition: transform 0.2s, border-color 0.2s;
        }
        .pres-color-opt:hover { transform: scale(1.15); }
        .pres-color-opt.selected { border-color: white; }
        .pres-settings-popup input[type=range] {
            width: 100%;
            accent-color: #3b82f6;
        }
        .pres-size-value {
            font-size: 0.75rem;
            color: #9ca3af;
            text-align: right;
        }
        
        /* Overlays */
        .pres-spotlight-overlay {
            position: fixed;
            inset: 0;
            pointer-events: none;
            z-index: 9999;
            display: none;
        }
        .pres-laser-pointer {
            position: fixed;
            border-radius: 50%;
            pointer-events: none;
            z-index: 10000;
            display: none;
            box-shadow: 0 0 15px currentColor;
        }
        .pres-drawing-canvas {
            position: fixed;
            inset: 0;
            z-index: 9998;
            pointer-events: none;
            touch-action: none;
            mix-blend-mode: multiply;
        }
        .pres-drawing-canvas.on-dark {
            mix-blend-mode: normal;
        }
        .pres-drawing-canvas.active {
            pointer-events: auto;
            cursor: crosshair;
        }
        
        /* Cursor States */
        body.pres-cursor-none { cursor: none !important; }
        body.pres-cursor-crosshair { cursor: crosshair !important; }
        
        /* Toolbar hidden indicator */
        .pres-toolbar-hint {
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
        .pres-toolbar-hint.visible { opacity: 1; }
        
        /* Help tooltip */
        .pres-help {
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
        .pres-help.visible {
            opacity: 1;
            pointer-events: auto;
        }
        .pres-help kbd {
            display: inline-block;
            padding: 2px 6px;
            background: rgba(255, 255, 255, 0.15);
            border-radius: 4px;
            margin: 0 2px;
            font-family: monospace;
            font-weight: 600;
        }
        .pres-help-section { margin-bottom: 8px; }
        .pres-help-section:last-child { margin-bottom: 0; }
        .pres-help-title {
            font-weight: 600;
            margin-bottom: 4px;
            color: #9ca3af;
            font-size: 0.75rem;
            text-transform: uppercase;
        }
    `;

    // Inject HTML
    const html = `
        <div class="pres-spotlight-overlay" id="presSpotlightOverlay"></div>
        <canvas class="pres-drawing-canvas" id="presDrawingCanvas"></canvas>
        <div class="pres-laser-pointer" id="presLaserPointer"></div>
        
        <div class="pres-toolbar-hint" id="presToolbarHint">Press <kbd>T</kbd> to show toolbar</div>
        
        <div class="presentation-toolbar" id="presToolbar">
            <div class="pres-drag-handle" id="presDragHandle" title="Drag to reposition toolbar">⋮⋮</div>
            <button class="pres-tool-btn" id="presBtnLaser" title="Laser Pointer (L)">
                <span style="color: #ef4444">🔴</span> Laser
            </button>
            <button class="pres-tool-btn" id="presBtnSpotlight" title="Spotlight (O)">
                <span style="color: #fbbf24">💡</span> Spotlight
            </button>
            <button class="pres-tool-btn" id="presBtnDraw" title="Draw (D)">
                <span style="color: #3b82f6">✏️</span> Draw
            </button>
            <button class="pres-tool-btn" id="presBtnHighlight" title="Highlight (M)">
                🖍️ Mark
            </button>
            <button class="pres-tool-btn" id="presBtnSettings" title="Settings">⚙️</button>
            <div class="pres-tool-separator"></div>
            <button class="pres-tool-btn" id="presBtnUndo" title="Undo (Ctrl+Z)">↩️</button>
            <button class="pres-tool-btn" id="presBtnClear" title="Clear All (Esc)">🗑️</button>
            <button class="pres-tool-btn" id="presBtnToggle" title="Toggle toolbar (T)">👁</button>
            
            <div class="pres-settings-popup" id="presSettingsPopup">
                <div id="presLaserSettings" class="pres-setting-group">
                    <div class="pres-setting-label">Laser Size</div>
                    <input type="range" min="10" max="50" value="20" id="presLaserSize">
                    <div class="pres-size-value" id="presLaserSizeValue">20px</div>
                    <div class="pres-setting-label" style="margin-top:8px">Laser Color</div>
                    <div class="pres-color-options" id="presLaserColors">
                        <div class="pres-color-opt selected" style="background:#ef4444" data-color="#ef4444"></div>
                        <div class="pres-color-opt" style="background:#3b82f6" data-color="#3b82f6"></div>
                        <div class="pres-color-opt" style="background:#22c55e" data-color="#22c55e"></div>
                        <div class="pres-color-opt" style="background:#f59e0b" data-color="#f59e0b"></div>
                    </div>
                </div>
                <div id="presSpotlightSettings" class="pres-setting-group">
                    <div class="pres-setting-label">Spotlight Size</div>
                    <input type="range" min="80" max="400" value="200" id="presSpotlightSize">
                    <div class="pres-size-value" id="presSpotlightSizeValue">200px</div>
                </div>
                <div id="presDrawSettings" class="pres-setting-group">
                    <div class="pres-setting-label">Pen Size</div>
                    <input type="range" min="2" max="20" value="3" id="presDrawSize">
                    <div class="pres-size-value" id="presDrawSizeValue">3px</div>
                    <div class="pres-setting-label" style="margin-top:8px">Pen Color</div>
                    <div class="pres-color-options" id="presDrawColors">
                        <div class="pres-color-opt selected" style="background:#ef4444" data-color="#ef4444"></div>
                        <div class="pres-color-opt" style="background:#3b82f6" data-color="#3b82f6"></div>
                        <div class="pres-color-opt" style="background:#22c55e" data-color="#22c55e"></div>
                        <div class="pres-color-opt" style="background:#f59e0b" data-color="#f59e0b"></div>
                        <div class="pres-color-opt" style="background:#ffffff; border:1px solid #666" data-color="#ffffff"></div>
                    </div>
                </div>
                <div id="presHighlightSettings" class="pres-setting-group">
                    <div class="pres-setting-label">Highlighter Size</div>
                    <input type="range" min="4" max="20" value="8" id="presHighlightSize">
                    <div class="pres-size-value" id="presHighlightSizeValue">8px</div>
                    <div class="pres-setting-label" style="margin-top:8px">Highlighter Color</div>
                    <div class="pres-color-options" id="presHighlightColors">
                        <div class="pres-color-opt selected" style="background:#fde047" data-color="#fde047"></div>
                        <div class="pres-color-opt" style="background:#86efac" data-color="#86efac"></div>
                        <div class="pres-color-opt" style="background:#93c5fd" data-color="#93c5fd"></div>
                        <div class="pres-color-opt" style="background:#fca5a5" data-color="#fca5a5"></div>
                        <div class="pres-color-opt" style="background:#ffffff; border:1px solid #666" data-color="#ffffff"></div>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="pres-help" id="presHelp">
            <div class="pres-help-section">
                <div class="pres-help-title">Tools</div>
                <kbd>L</kbd> Laser &nbsp;
                <kbd>O</kbd> Spotlight &nbsp;
                <kbd>D</kbd> Draw &nbsp;
                <kbd>M</kbd> Highlight<br>
                <kbd>Ctrl+Z</kbd> Undo &nbsp;
                <kbd>Esc</kbd> Clear/Exit
            </div>
            <div class="pres-help-section">
                <div class="pres-help-title">Display</div>
                <kbd>T</kbd> Toggle toolbar &nbsp;
                <kbd>H</kbd> This help
            </div>
        </div>
    `;

    function initPresentationTools() {
        // Inject styles
        const styleEl = document.createElement('style');
        styleEl.textContent = styles;
        document.head.appendChild(styleEl);

        // Inject HTML
        const container = document.createElement('div');
        container.innerHTML = html;
        while (container.firstChild) {
            document.body.appendChild(container.firstChild);
        }

        // State
        const state = {
            activeTool: null,
            isDrawing: false,
            currentPath: [],
            drawHistory: [],
            inkOnDark: false,
            toolbarHidden: false,
            settingsOpen: false,
            settings: {
                laser: { size: 20, color: '#ef4444' },
                spotlight: { size: 200 },
                draw: { size: 3, color: '#ef4444' },
                highlight: { size: 8, color: '#fde047' }
            },
            toolbarTimeout: null,
            // Drag state
            isDragging: false,
            dragStartX: 0,
            dragStartY: 0,
            toolbarStartX: 0,
            toolbarStartY: 0,
            toolbarPosition: { x: null, y: null },
            // Hide state
            hiddenUntil: 0
        };

        // Elements
        const els = {
            toolbar: document.getElementById('presToolbar'),
            settingsPopup: document.getElementById('presSettingsPopup'),
            dragHandle: document.getElementById('presDragHandle'),
            toolbarHint: document.getElementById('presToolbarHint'),
            help: document.getElementById('presHelp'),
            laser: document.getElementById('presLaserPointer'),
            spotlight: document.getElementById('presSpotlightOverlay'),
            canvas: document.getElementById('presDrawingCanvas'),
            ctx: document.getElementById('presDrawingCanvas').getContext('2d'),
            // Buttons
            btnLaser: document.getElementById('presBtnLaser'),
            btnSpotlight: document.getElementById('presBtnSpotlight'),
            btnDraw: document.getElementById('presBtnDraw'),
            btnHighlight: document.getElementById('presBtnHighlight'),
            btnSettings: document.getElementById('presBtnSettings'),
            btnUndo: document.getElementById('presBtnUndo'),
            btnClear: document.getElementById('presBtnClear'),
            btnToggle: document.getElementById('presBtnToggle'),
            // Size displays
            laserSizeValue: document.getElementById('presLaserSizeValue'),
            spotlightSizeValue: document.getElementById('presSpotlightSizeValue'),
            drawSizeValue: document.getElementById('presDrawSizeValue'),
            highlightSizeValue: document.getElementById('presHighlightSizeValue'),
            // Settings inputs
            laserSize: document.getElementById('presLaserSize'),
            spotlightSize: document.getElementById('presSpotlightSize'),
            drawSize: document.getElementById('presDrawSize'),
            highlightSize: document.getElementById('presHighlightSize')
        };

        // Canvas resize
        function resizeCanvas() {
            els.canvas.width = window.innerWidth;
            els.canvas.height = window.innerHeight;
            redrawCanvas();
        }
        window.addEventListener('resize', resizeCanvas);
        resizeCanvas();

        // Toolbar visibility
        function showToolbar() {
            if (state.toolbarHidden) return;
            if (Date.now() < state.hiddenUntil) return;

            els.toolbar.classList.remove('hidden-temp', 'hidden-toggle');
            els.toolbar.classList.add('visible');
            els.toolbarHint.classList.remove('visible');

            clearTimeout(state.toolbarTimeout);
            state.toolbarTimeout = setTimeout(() => {
                if (!state.settingsOpen && !state.isDragging && !state.activeTool) {
                    els.toolbar.classList.remove('visible');
                }
            }, 3000);
        }

        function toggleToolbar() {
            // An auto-hidden toolbar is not "hidden": T brings it back first.
            if (!state.toolbarHidden && !els.toolbar.classList.contains('visible')) {
                state.hiddenUntil = 0;
                showToolbar();
                return;
            }
            state.toolbarHidden = !state.toolbarHidden;

            if (state.toolbarHidden) {
                els.toolbar.classList.add('hidden-toggle');
                els.toolbar.classList.remove('visible');
                closeSettings();
                // Show hint briefly
                els.toolbarHint.classList.add('visible');
                setTimeout(() => els.toolbarHint.classList.remove('visible'), 3000);
            } else {
                els.toolbar.classList.remove('hidden-toggle');
                showToolbar();
            }
        }

        function hideToolbarTemporarily(duration = 20000) {
            state.hiddenUntil = Date.now() + duration;
            els.toolbar.classList.add('hidden-temp');
            els.toolbar.classList.remove('visible');
            clearTimeout(state.toolbarTimeout);

            setTimeout(() => {
                els.toolbar.classList.remove('hidden-temp');
                state.hiddenUntil = 0;
            }, duration);
        }

        function isNearToolbarEdge(e) {
            const margin = 100;
            const pos = state.toolbarPosition;

            if (pos.x === null && pos.y === null) {
                return window.innerHeight - e.clientY < margin;
            }

            const rect = els.toolbar.getBoundingClientRect();
            const nearX = e.clientX >= rect.left - margin && e.clientX <= rect.right + margin;
            const nearY = e.clientY >= rect.top - margin && e.clientY <= rect.bottom + margin;
            return nearX && nearY;
        }

        // Tool toggling
        function toggleTool(tool) {
            if (state.activeTool === tool) {
                deactivateTool();
                return;
            }

            deactivateTool();
            state.activeTool = tool;

            const btnMap = {
                laser: els.btnLaser,
                spotlight: els.btnSpotlight,
                draw: els.btnDraw,
                highlight: els.btnHighlight
            };

            if (btnMap[tool]) btnMap[tool].classList.add('active');

            if (tool === 'laser') {
                document.body.classList.add('pres-cursor-none');
                els.laser.style.display = 'block';
                els.laser.style.width = state.settings.laser.size + 'px';
                els.laser.style.height = state.settings.laser.size + 'px';
                els.laser.style.background = state.settings.laser.color;
                els.laser.style.boxShadow = `0 0 15px ${state.settings.laser.color}`;
                updateSettingsUI('laser');
            } else if (tool === 'spotlight') {
                document.body.classList.add('pres-cursor-none');
                els.spotlight.style.display = 'block';
                updateSettingsUI('spotlight');
            } else if (tool === 'draw' || tool === 'highlight') {
                document.body.classList.add('pres-cursor-crosshair');
                updateInkMode();
                els.canvas.classList.add('active');
                updateSettingsUI(tool);
            }

            // Keep toolbar visible while tool is active
            clearTimeout(state.toolbarTimeout);
            els.toolbar.classList.add('visible');
        }

        function deactivateTool() {
            state.activeTool = null;
            document.body.classList.remove('pres-cursor-none', 'pres-cursor-crosshair');
            els.laser.style.display = 'none';
            els.spotlight.style.display = 'none';
            els.canvas.classList.remove('active');

            [els.btnLaser, els.btnSpotlight, els.btnDraw, els.btnHighlight]
                .forEach(btn => btn.classList.remove('active'));
        }

        function updateToolCursor(x, y) {
            if (state.activeTool === 'laser') {
                const size = state.settings.laser.size;
                els.laser.style.left = (x - size / 2) + 'px';
                els.laser.style.top = (y - size / 2) + 'px';
            } else if (state.activeTool === 'spotlight') {
                const size = state.settings.spotlight.size;
                els.spotlight.style.background =
                    `radial-gradient(circle ${size}px at ${x}px ${y}px, transparent 0%, transparent 100%, rgba(0, 0, 0, 0.85) ${size}px)`;
            }
        }

        // Settings
        function toggleSettings() {
            state.settingsOpen = !state.settingsOpen;

            if (state.settingsOpen) {
                els.settingsPopup.classList.add('show');
                els.btnSettings.classList.add('active');
                updateSettingsUI(state.activeTool || 'laser');
            } else {
                closeSettings();
            }
        }

        function closeSettings() {
            state.settingsOpen = false;
            els.settingsPopup.classList.remove('show');
            els.btnSettings.classList.remove('active');
        }

        function updateSettingsUI(tool) {
            document.querySelectorAll('.pres-setting-group').forEach(g => g.classList.remove('active'));
            const group = document.getElementById('pres' + tool.charAt(0).toUpperCase() + tool.slice(1) + 'Settings');
            if (group) group.classList.add('active');
        }

        function updateSetting(tool, prop, value) {
            if (prop === 'color') {
                state.settings[tool][prop] = value;
            } else {
                state.settings[tool][prop] = parseInt(value);
            }

            // Apply changes immediately
            if (tool === 'laser') {
                els.laser.style.width = state.settings.laser.size + 'px';
                els.laser.style.height = state.settings.laser.size + 'px';
                els.laser.style.background = state.settings.laser.color;
                els.laser.style.boxShadow = `0 0 15px ${state.settings.laser.color}`;
                els.laserSizeValue.textContent = state.settings.laser.size + 'px';
            } else if (tool === 'spotlight') {
                els.spotlightSizeValue.textContent = state.settings.spotlight.size + 'px';
            } else if (tool === 'draw') {
                els.drawSizeValue.textContent = state.settings.draw.size + 'px';
            } else if (tool === 'highlight') {
                els.highlightSizeValue.textContent = state.settings.highlight.size + 'px';
            }

            // Update color selection UI
            if (prop === 'color') {
                const colorContainer = document.getElementById('pres' + tool.charAt(0).toUpperCase() + tool.slice(1) + 'Colors');
                if (colorContainer) {
                    colorContainer.querySelectorAll('.pres-color-opt').forEach(opt => {
                        opt.classList.toggle('selected', opt.dataset.color === value);
                    });
                }
            }

            showToolbar();
        }

        // Drawing
        // Multiply keeps text black under the marker on light pages, but on a
        // dark page it turns all ink near-black. There, ink blends normally
        // and the marker is translucent so the text under it stays readable.
        function pageIsDark() {
            const luminance = el => {
                for (; el; el = el.parentElement) {
                    const style = getComputedStyle(el);
                    const color = style.backgroundColor.match(/[\d.]+/g);
                    const fill = color && (color[3] === undefined || +color[3] > 0.5)
                        ? color : style.backgroundImage.match(/rgba?\(([^)]+)\)/)?.[1].match(/[\d.]+/g);
                    if (fill) return (0.2126 * fill[0] + 0.7152 * fill[1] + 0.0722 * fill[2]) / 255;
                }
                return 1;
            };
            const points = [[0.5, 0.5], [0.25, 0.25], [0.75, 0.25], [0.25, 0.75], [0.75, 0.75]];
            return points.filter(([x, y]) =>
                luminance(document.elementFromPoint(innerWidth * x, innerHeight * y)) < 0.4).length > 2;
        }

        function updateInkMode() {
            const dark = pageIsDark();
            if (dark === state.inkOnDark) return;
            state.inkOnDark = dark;
            els.canvas.classList.toggle('on-dark', dark);
            redrawCanvas();
        }

        function setStrokeStyle(tool, color, size) {
            els.ctx.strokeStyle = color;
            els.ctx.lineWidth = size;
            els.ctx.lineCap = 'round';
            els.ctx.lineJoin = 'round';
            els.ctx.globalCompositeOperation = 'source-over';
            els.ctx.globalAlpha = tool === 'highlight' && state.inkOnDark ? 0.4 : 1;
            els.ctx.shadowBlur = 0;
            els.ctx.shadowColor = 'transparent';
        }

        function tracePath(path) {
            els.ctx.beginPath();
            path.forEach((p, i) => i ? els.ctx.lineTo(p.x, p.y) : els.ctx.moveTo(p.x, p.y));
            els.ctx.stroke();
        }

        function startDrawing(e) {
            if (!state.activeTool || (state.activeTool !== 'draw' && state.activeTool !== 'highlight')) return;

            state.isDrawing = true;
            const { clientX: x, clientY: y } = e.touches?.[0] ?? e;

            state.currentPath = [{ x, y }];
            const tool = state.settings[state.activeTool];
            setStrokeStyle(state.activeTool, tool.color, tool.size);
            els.ctx.beginPath();
            els.ctx.moveTo(x, y);
        }

        function draw(e) {
            if (!state.isDrawing) return;
            const { clientX: x, clientY: y } = e.touches?.[0] ?? e;

            state.currentPath.push({ x, y });
            if (els.ctx.globalAlpha < 1) {
                // Stroking a growing translucent path again would darken its start.
                const tool = state.settings[state.activeTool];
                redrawCanvas();
                setStrokeStyle(state.activeTool, tool.color, tool.size);
                tracePath(state.currentPath);
            } else {
                els.ctx.lineTo(x, y);
                els.ctx.stroke();
            }
        }

        function stopDrawing() {
            if (state.isDrawing) {
                state.isDrawing = false;
                state.drawHistory.push({
                    path: state.currentPath,
                    tool: state.activeTool,
                    color: state.activeTool === 'draw'
                        ? state.settings.draw.color
                        : state.settings.highlight.color,
                    size: state.activeTool === 'draw'
                        ? state.settings.draw.size
                        : state.settings.highlight.size
                });
            }
        }

        function undoDrawing() {
            if (state.drawHistory.length > 0) {
                state.drawHistory.pop();
                redrawCanvas();
            }
            showToolbar();
        }

        function clearDrawing() {
            state.drawHistory = [];
            els.ctx.clearRect(0, 0, els.canvas.width, els.canvas.height);
            showToolbar();
        }

        function redrawCanvas() {
            els.ctx.clearRect(0, 0, els.canvas.width, els.canvas.height);
            state.drawHistory.forEach(stroke => {
                setStrokeStyle(stroke.tool, stroke.color, stroke.size);
                tracePath(stroke.path);
            });
            els.ctx.globalAlpha = 1;
        }

        // Drag functionality
        function startDrag(e) {
            e.preventDefault();
            state.isDragging = true;
            els.toolbar.classList.add('dragging');

            const { clientX, clientY } = e.touches?.[0] ?? e;

            state.dragStartX = clientX;
            state.dragStartY = clientY;

            const rect = els.toolbar.getBoundingClientRect();
            state.toolbarStartX = rect.left;
            state.toolbarStartY = rect.top;

            showToolbar();
        }

        function doDrag(e) {
            if (!state.isDragging) return;

            const { clientX, clientY } = e.touches?.[0] ?? e;

            const deltaX = clientX - state.dragStartX;
            const deltaY = clientY - state.dragStartY;

            let newX = state.toolbarStartX + deltaX;
            let newY = state.toolbarStartY + deltaY;

            const rect = els.toolbar.getBoundingClientRect();
            const maxX = window.innerWidth - rect.width;
            const maxY = window.innerHeight - rect.height;

            newX = Math.max(0, Math.min(newX, maxX));
            newY = Math.max(0, Math.min(newY, maxY));

            els.toolbar.style.left = newX + 'px';
            els.toolbar.style.top = newY + 'px';
            els.toolbar.style.bottom = 'auto';
            els.toolbar.style.transform = 'none';

            state.toolbarPosition = { x: newX, y: newY };
        }

        function endDrag() {
            if (state.isDragging) {
                state.isDragging = false;
                els.toolbar.classList.remove('dragging');
                showToolbar();
            }
        }

        // Event listeners
        document.addEventListener('mousemove', (e) => {
            if (isNearToolbarEdge(e)) {
                showToolbar();
            }
            if (state.activeTool) {
                requestAnimationFrame(() => updateToolCursor(e.clientX, e.clientY));
            }
        });

        // Button clicks
        els.btnLaser.onclick = () => toggleTool('laser');
        els.btnSpotlight.onclick = () => toggleTool('spotlight');
        els.btnDraw.onclick = () => toggleTool('draw');
        els.btnHighlight.onclick = () => toggleTool('highlight');
        els.btnSettings.onclick = () => toggleSettings();
        els.btnUndo.onclick = () => undoDrawing();
        els.btnClear.onclick = () => { clearDrawing(); deactivateTool(); };
        els.btnToggle.onclick = () => toggleToolbar();
        els.toolbar.addEventListener('click', (e) => {
            if (e.detail > 0) e.target.closest('button')?.blur();
        });

        // Settings sliders
        els.laserSize.oninput = (e) => updateSetting('laser', 'size', e.target.value);
        els.spotlightSize.oninput = (e) => updateSetting('spotlight', 'size', e.target.value);
        els.drawSize.oninput = (e) => updateSetting('draw', 'size', e.target.value);
        els.highlightSize.oninput = (e) => updateSetting('highlight', 'size', e.target.value);

        // Color options
        document.querySelectorAll('#presLaserColors .pres-color-opt').forEach(c => {
            c.onclick = () => updateSetting('laser', 'color', c.dataset.color);
        });
        document.querySelectorAll('#presDrawColors .pres-color-opt').forEach(c => {
            c.onclick = () => updateSetting('draw', 'color', c.dataset.color);
        });
        document.querySelectorAll('#presHighlightColors .pres-color-opt').forEach(c => {
            c.onclick = () => updateSetting('highlight', 'color', c.dataset.color);
        });

        // Drawing events
        els.canvas.addEventListener('mousedown', startDrawing);
        els.canvas.addEventListener('mousemove', draw);
        els.canvas.addEventListener('mouseup', stopDrawing);
        els.canvas.addEventListener('mouseout', stopDrawing);
        els.canvas.addEventListener('touchstart', (e) => { e.preventDefault(); startDrawing(e); });
        els.canvas.addEventListener('touchmove', (e) => { e.preventDefault(); draw(e); });
        els.canvas.addEventListener('touchend', stopDrawing);

        // Drag handle
        els.dragHandle.addEventListener('mousedown', startDrag);
        els.dragHandle.addEventListener('touchstart', startDrag);
        document.addEventListener('mousemove', doDrag);
        document.addEventListener('touchmove', doDrag);
        document.addEventListener('mouseup', endDrag);
        document.addEventListener('touchend', endDrag);

        // Keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            if (e.target.closest?.('input, textarea, select') || e.target.isContentEditable) return;
            if (e.altKey || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() !== 'z')) return;

            switch (e.key.toLowerCase()) {
                case 'l':
                    toggleTool('laser');
                    break;
                case 'o':
                    toggleTool('spotlight');
                    break;
                case 'd':
                    toggleTool('draw');
                    break;
                case 'm':
                    toggleTool('highlight');
                    break;
                case 't':
                    toggleToolbar();
                    break;
                case 'h':
                    if (!state.activeTool) {
                        els.help.classList.toggle('visible');
                    }
                    break;
                case 'escape':
                    closeSettings();
                    clearDrawing();
                    deactivateTool();
                    els.help.classList.remove('visible');
                    break;
                case 'z':
                    if (e.ctrlKey || e.metaKey) {
                        e.preventDefault();
                        undoDrawing();
                    }
                    break;
            }
        });

        // Click to show toolbar (not on toolbar itself)
        document.addEventListener('click', (e) => {
            if (!els.toolbar.contains(e.target)) {
                showToolbar();
                if (state.settingsOpen && !els.settingsPopup.contains(e.target)) {
                    closeSettings();
                }
            }
        });

        // Show help briefly on start
        els.help.classList.add('visible');
        setTimeout(() => els.help.classList.remove('visible'), 4000);

        console.log('PresentationTools initialized with highlight, toggle, and help features');
    }

    // Auto-init when DOM ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initPresentationTools);
    } else {
        initPresentationTools();
    }
})();
