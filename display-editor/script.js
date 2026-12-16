const isOmsi = typeof window.omsi !== "undefined";
if (isOmsi) {
    document.body.classList.remove("studio-mode");
    document.body.classList.add("omsi-live");
}

const loadedFonts = {
    Aesys14x24M: false,
    Aesys16x16: false,
    Aesys7x14M: false,
    Aesys6x10M: false
};

// Font proporzionale Aesys 8 righe con minuscole autentiche (baseline riga 6, discendenti riga 7)
const TICKER_8ROW = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001", "00000"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110", "00000"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111", "00000"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110", "00000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111", "00000"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000", "00000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01111", "00000"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001", "00000"],
    "I": ["111", "010", "010", "010", "010", "010", "111", "000"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100", "00000"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001", "00000"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111", "00000"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001", "00000"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001", "00000"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110", "00000"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000", "00000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101", "00000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001", "00000"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110", "00000"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100", "00000"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110", "00000"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100", "00000"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001", "00000"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001", "00000"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100", "00000"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111", "00000"],
    "a": ["0000", "0000", "0110", "0001", "0111", "1001", "0111", "0000"],
    "b": ["1000", "1000", "1110", "1001", "1001", "1001", "1110", "0000"],
    "c": ["0000", "0000", "0111", "1000", "1000", "1000", "0111", "0000"],
    "d": ["0001", "0001", "0111", "1001", "1001", "1001", "0111", "0000"],
    "e": ["0000", "0000", "0110", "1001", "1111", "1000", "0111", "0000"],
    "f": ["0011", "0100", "1110", "0100", "0100", "0100", "0100", "0000"],
    "g": ["0000", "0000", "0111", "1001", "1001", "0111", "0001", "0110"],
    "h": ["1000", "1000", "1110", "1001", "1001", "1001", "1001", "0000"],
    "i": ["1", "0", "1", "1", "1", "1", "1", "0"],
    "j": ["001", "000", "001", "001", "001", "001", "101", "010"],
    "k": ["1000", "1000", "1001", "1010", "1100", "1010", "1001", "0000"],
    "l": ["10", "10", "10", "10", "10", "10", "01", "00"],
    "m": ["00000", "00000", "11010", "10101", "10101", "10101", "10101", "00000"],
    "n": ["0000", "0000", "1110", "1001", "1001", "1001", "1001", "0000"],
    "o": ["0000", "0000", "0110", "1001", "1001", "1001", "0110", "0000"],
    "p": ["0000", "0000", "1110", "1001", "1001", "1110", "1000", "1000"],
    "q": ["0000", "0000", "0111", "1001", "1001", "0111", "0001", "0001"],
    "r": ["0000", "0000", "1011", "1100", "1000", "1000", "1000", "0000"],
    "s": ["0000", "0000", "0111", "1000", "0110", "0001", "1110", "0000"],
    "t": ["010", "010", "111", "010", "010", "010", "001", "000"],
    "u": ["0000", "0000", "1001", "1001", "1001", "1001", "0111", "0000"],
    "v": ["00000", "00000", "10001", "10001", "10001", "01010", "00100", "00000"],
    "w": ["00000", "00000", "10001", "10101", "10101", "10101", "01010", "00000"],
    "x": ["0000", "0000", "1001", "0110", "0110", "1001", "1001", "0000"],
    "y": ["0000", "0000", "1001", "1001", "1001", "0111", "0001", "0110"],
    "z": ["0000", "0000", "1111", "0010", "0100", "1000", "1111", "0000"],
    "à": ["0100", "0010", "0110", "0001", "0111", "1001", "0111", "0000"],
    "è": ["0100", "0010", "0110", "1001", "1111", "1000", "0111", "0000"],
    "é": ["0010", "0100", "0110", "1001", "1111", "1000", "0111", "0000"],
    "ì": ["10", "01", "10", "10", "10", "10", "10", "00"],
    "ò": ["0100", "0010", "0110", "1001", "1001", "1001", "0110", "0000"],
    "ù": ["0100", "0010", "1001", "1001", "1001", "1001", "0111", "0000"],
    "0": ["0110", "1001", "1011", "1101", "1001", "1001", "0110", "0000"],
    "1": ["010", "110", "010", "010", "010", "010", "111", "000"],
    "2": ["0110", "1001", "0001", "0010", "0100", "1000", "1111", "0000"],
    "3": ["1110", "0001", "0001", "0110", "0001", "0001", "1110", "0000"],
    "4": ["0011", "0101", "1001", "1111", "0001", "0001", "0001", "0000"],
    "5": ["1111", "1000", "1110", "0001", "0001", "1001", "0110", "0000"],
    "6": ["0111", "1000", "1110", "1001", "1001", "1001", "0110", "0000"],
    "7": ["1111", "0001", "0010", "0100", "0100", "0100", "0100", "0000"],
    "8": ["0110", "1001", "1001", "0110", "1001", "1001", "0110", "0000"],
    "9": ["0110", "1001", "1001", "0111", "0001", "0001", "1110", "0000"],
    "'": ["1", "1", "0", "0", "0", "0", "0", "0"],
    ".": ["0", "0", "0", "0", "0", "1", "1", "0"],
    ",": ["0", "0", "0", "0", "0", "1", "1", "1"],
    ":": ["0", "1", "1", "0", "0", "1", "1", "0"],
    "-": ["000", "000", "000", "111", "000", "000", "000", "000"],
    "/": ["0001", "0001", "0010", "0010", "0100", "0100", "1000", "0000"],
    "!": ["1", "1", "1", "1", "1", "0", "1", "0"],
    "?": ["0110", "1001", "0001", "0010", "0100", "0000", "0100", "0000"],
    " ": ["000", "000", "000", "000", "000", "000", "000", "000"]
};

function updateFontStatusUI() {
    if (isOmsi) return;
    const map = [
        ["Aesys14x24M", "st14x24", "aesys-14x24m.otf"],
        ["Aesys16x16", "st16x16", "aesys-16x16.otf"],
        ["Aesys7x14M", "st7x14", "aesys-7x14m.otf"],
        ["Aesys6x10M", "st6x10", "aesys-6x10m.otf"]
    ];
    for (const [fam, elId, label] of map) {
        const el = document.getElementById(elId);
        if (loadedFonts[fam]) {
            el.className = "ok";
            el.textContent = `✓ ${label} attivo`;
        } else {
            el.className = "warn";
            el.textContent = `• ${label} (estrai nella cartella o carica)`;
        }
    }
}

async function checkAndLoadFonts() {
    const specs = [
        ["Aesys14x24M", "24px Aesys14x24M"],
        ["Aesys16x16", "16px Aesys16x16"],
        ["Aesys7x14M", "14px Aesys7x14M"],
        ["Aesys6x10M", "10px Aesys6x10M"]
    ];
    for (const [fam, desc] of specs) {
        try {
            await document.fonts.load(desc);
            loadedFonts[fam] = document.fonts.check(desc);
        } catch (_) {
            loadedFonts[fam] = false;
        }
    }
    updateFontStatusUI();
    renderDisplay();
}

async function registerUploadedOtf(file) {
    const name = file.name.toLowerCase();
    let targetFamily = null;
    if (name.includes("14x24")) targetFamily = "Aesys14x24M";
    else if (name.includes("16x16")) targetFamily = "Aesys16x16";
    else if (name.includes("7x14")) targetFamily = "Aesys7x14M";
    else if (name.includes("6x10")) targetFamily = "Aesys6x10M";
    if (!targetFamily) return;

    const buf = await file.arrayBuffer();
    const face = new FontFace(targetFamily, buf);
    await face.load();
    document.fonts.add(face);
    loadedFonts[targetFamily] = true;
}

const DEFAULT_PRESETS = {
    "3": { cols: 224, rows: 32, line: "3", lineH: 28, lineCols: 32, layout: "2row_ticker", destFont: "condensed_7x14m", dest1: "MATTARELLA", dest2: "", ticker: "Salgo e convalido", tickerFont: "AesysLowercase8", expand: 135, condH: 20 },
    "5": { cols: 224, rows: 32, line: "5", lineH: 28, lineCols: 32, layout: "2row_ticker", destFont: "expanded_14x24m", dest1: "LA TORRE", dest2: "", ticker: "Salgo e convalido", tickerFont: "AesysLowercase8", expand: 138, condH: 20 },
    "3B": { cols: 224, rows: 32, line: "3B", lineH: 28, lineCols: 36, layout: "2row_ticker", destFont: "condensed_7x14m", dest1: "NONANTOLANA 1010", dest2: "", ticker: "Salgo e convalido", tickerFont: "AesysLowercase8", expand: 135, condH: 20 },
    "7_16": { cols: 224, rows: 32, line: "7", lineH: 28, lineCols: 32, layout: "2row_16x16", destFont: "dual_16x16", dest1: "STAZIONE FS", dest2: "AUTOSTAZIONE", ticker: "Salgo e convalido", tickerFont: "AesysLowercase8", expand: 135, condH: 20 },
    "7_3R_16": { cols: 224, rows: 32, line: "7", lineH: 28, lineCols: 32, layout: "3row_ticker", destFont: "dual_16x16", dest1: "STAZIONE FS", dest2: "AUTOSTAZIONE", ticker: "Salgo e convalido", tickerFont: "AesysLowercase8", expand: 135, condH: 14 },
    "7_3R": { cols: 224, rows: 32, line: "7", lineH: 28, lineCols: 32, layout: "3row_ticker", destFont: "condensed_7x14m", dest1: "GOTTARDI", dest2: "VIA EMILIA", ticker: "Salgo e convalido", tickerFont: "AesysLowercase8", expand: 135, condH: 14 },
    "LAT_6x10": { cols: 144, rows: 32, line: "3B", lineH: 26, lineCols: 28, layout: "3row_ticker", destFont: "compact_6x10m", dest1: "STAZIONE FS", dest2: "NONANTOLANA", ticker: "Salgo e convalido", tickerFont: "AesysLowercase8", expand: 135, condH: 10 },
    "11Z": { cols: 224, rows: 32, line: "11", lineH: 28, lineCols: 34, layout: "2row_ticker", destFont: "expanded_14x24m", dest1: "ZODIACO", dest2: "", ticker: "Salgo e convalido", tickerFont: "AesysLowercase8", expand: 135, condH: 20 }
};

let savedStyles = JSON.parse(localStorage.getItem("aesys_modena_direct_v4") || "null") || structuredClone(DEFAULT_PRESETS);

const state = {
    ...structuredClone(DEFAULT_PRESETS["3B"]),
    speed: 24,
    color: "#ff9d00",
    glow: 4,
    scrollOffset: 0
};

const canvas = document.getElementById("ledCanvas");
const ctx = canvas.getContext("2d");

function buildFontCss(fontFamily, fontPx) {
    if (fontFamily === "Aesys14x24M") {
        return `${fontPx}px "Aesys14x24M", "Liberation Sans", Arial, sans-serif`;
    }
    if (fontFamily === "Aesys16x16") {
        return `${fontPx}px "Aesys16x16", "Liberation Sans", Arial, sans-serif`;
    }
    if (fontFamily === "Aesys7x14M") {
        return `${fontPx}px "Aesys7x14M", "Liberation Sans Narrow", "Arial Narrow", sans-serif`;
    }
    if (fontFamily === "Aesys6x10M") {
        return `${fontPx}px "Aesys6x10M", "Liberation Sans Narrow", "Arial Narrow", sans-serif`;
    }
    return `600 ${fontPx}px "Aesys7x14M", "Liberation Sans Narrow", "Arial Narrow", sans-serif`;
}

function drawDirectFont(text, box, fontFamily, nativePx, targetH, scaleX = 1.0, align = "center") {
    const clean = (text || "").trim();
    if (!clean) return;

    ctx.save();
    ctx.beginPath();
    ctx.rect(box.x, box.y, box.w, box.h);
    ctx.clip();

    ctx.font = buildFontCss(fontFamily, nativePx);
    ctx.fillStyle = state.color;
    if (state.glow > 0) {
        ctx.shadowColor = state.color;
        ctx.shadowBlur = state.glow;
    }

    const m = ctx.measureText(clean);
    const ascent = m.actualBoundingBoxAscent || nativePx * 0.78;
    const descent = m.actualBoundingBoxDescent || 0;
    const inkH = Math.max(1, ascent + descent);
    const rawW = Math.max(1, m.width);

    const scaleY = targetH / inkH;
    const maxFitScaleX = (box.w - 8) / rawW;
    const effScaleX = scaleX > maxFitScaleX ? Math.max(0.55, maxFitScaleX) : scaleX;

    const finalW = rawW * effScaleX;
    const finalH = inkH * scaleY;

    const drawX = align === "center"
        ? box.x + (box.w - finalW) / 2
        : box.x + 4;
    const baselineY = box.y + (box.h - finalH) / 2 + ascent * scaleY;

    ctx.translate(drawX, baselineY);
    ctx.scale(effScaleX, scaleY);
    ctx.fillText(clean, 0, 0);
    ctx.restore();
}

function drawDirectTicker(text, box, scrollUnits, scale) {
    const clean = (text || "").trim();
    if (!clean) return;

    const fam = state.tickerFont || "AesysLowercase8";

    ctx.save();
    ctx.beginPath();
    ctx.rect(box.x, box.y, box.w, box.h);
    ctx.clip();

    ctx.fillStyle = state.color;
    if (state.glow > 0) {
        ctx.shadowColor = state.color;
        ctx.shadowBlur = state.glow;
    }

    if (fam === "AesysLowercase8") {
        // Rendering vettoriale con vere minuscole Aesys a 8 righe
        const glyphs = [...clean].map(ch => TICKER_8ROW[ch] || TICKER_8ROW[ch.toUpperCase()] || TICKER_8ROW[" "]);
        const gapUnits = 1;
        const totalUnitsW = glyphs.reduce((acc, g) => acc + g[0].length, 0) + gapUnits * Math.max(0, glyphs.length - 1);
        const textPxW = totalUnitsW * scale;
        const loopSpan = box.w + textPxW + 24 * scale;

        let cursorX = box.x + box.w - ((scrollUnits * scale) % loopSpan);
        const startY = box.y + (box.h - 8 * scale) / 2;
        const dotR = scale * 0.42;

        ctx.beginPath();
        for (const g of glyphs) {
            const gW = g[0].length;
            if (cursorX + gW * scale >= box.x && cursorX <= box.x + box.w) {
                for (let r = 0; r < 8; r++) {
                    const rowStr = g[r];
                    const cy = startY + (r + 0.5) * scale;
                    for (let c = 0; c < gW; c++) {
                        if (rowStr[c] === "1") {
                            const cx = cursorX + (c + 0.5) * scale;
                            ctx.moveTo(cx + dotR, cy);
                            ctx.arc(cx, cy, dotR, 0, Math.PI * 2);
                        }
                    }
                }
            }
            cursorX += (gW + gapUnits) * scale;
        }
        ctx.fill();
        ctx.restore();
        return;
    }

    // Rendering diretto .OTF per il ticker se selezionato manualmente
    const baseUnits = fam === "Aesys6x10M" ? 10 : 14;
    const nativePx = baseUnits * scale;
    ctx.font = buildFontCss(fam, nativePx);

    const m = ctx.measureText(clean);
    const ascent = m.actualBoundingBoxAscent || nativePx * 0.78;
    const descent = m.actualBoundingBoxDescent || nativePx * 0.12;
    const inkH = Math.max(1, ascent + descent);
    const textW = m.width;

    const targetH = box.h * 0.84;
    const scaleY = targetH / inkH;
    const finalH = inkH * scaleY;
    const baselineY = box.y + (box.h - finalH) / 2 + ascent * scaleY;

    const loopSpan = box.w + textW + 24 * scale;
    const drawX = box.x + box.w - ((scrollUnits * scale) % loopSpan);

    ctx.translate(drawX, baselineY);
    ctx.scale(1, scaleY);
    ctx.fillText(clean, 0, 0);
    ctx.restore();
}

function resolveDestSpec(destFontMode, text, layout) {
    const expandScale = state.expand / 100;

    if (destFontMode === "compact_6x10m") {
        const targetUnits = layout === "3row_ticker" ? 10 : (layout === "2row_16x16" ? 13 : (layout === "1row_full" ? 24 : state.condH));
        return { family: "Aesys6x10M", nativeUnits: 10, targetUnits, scaleX: 1.0 };
    }
    if (destFontMode === "dual_16x16") {
        const targetUnits = layout === "3row_ticker" ? 10 : (layout === "2row_16x16" ? 15 : (layout === "1row_full" ? 26 : 22));
        return { family: "Aesys16x16", nativeUnits: 16, targetUnits, scaleX: 1.0 };
    }
    if (destFontMode === "condensed_7x14m") {
        const targetUnits = layout === "3row_ticker" ? 10 : (layout === "2row_16x16" ? 14 : (layout === "1row_full" ? 26 : state.condH));
        return { family: "Aesys7x14M", nativeUnits: 14, targetUnits, scaleX: 1.0 };
    }
    if (destFontMode === "expanded_14x24m") {
        const targetUnits = layout === "3row_ticker" ? 10 : (layout === "2row_16x16" ? 14 : (layout === "1row_full" ? 28 : 24));
        return { family: "Aesys14x24M", nativeUnits: 24, targetUnits, scaleX: expandScale };
    }
    if (destFontMode === "normal_14x24m") {
        const targetUnits = layout === "3row_ticker" ? 10 : (layout === "2row_16x16" ? 14 : (layout === "1row_full" ? 28 : 24));
        return { family: "Aesys14x24M", nativeUnits: 24, targetUnits, scaleX: 1.0 };
    }

    if (layout === "2row_16x16") {
        return { family: "Aesys16x16", nativeUnits: 16, targetUnits: 15, scaleX: 1.0 };
    }
    if (layout === "3row_ticker") {
        return { family: "Aesys7x14M", nativeUnits: 14, targetUnits: 10, scaleX: 1.0 };
    }
    if (text.trim().length <= 9) {
        return { family: "Aesys14x24M", nativeUnits: 24, targetUnits: 24, scaleX: expandScale };
    }
    return { family: "Aesys7x14M", nativeUnits: 14, targetUnits: state.condH, scaleX: 1.0 };
}

function renderDisplay() {
    const { cols, rows, line, lineH, lineCols, layout, destFont, dest1, dest2, ticker } = state;
    const scale = 8;

    canvas.width = cols * scale;
    canvas.height = rows * scale;

    ctx.fillStyle = "#060606";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    const isRearOnly = cols <= 56;
    const leftUnits = isRearOnly ? cols : Math.min(lineCols, Math.floor(cols * 0.36));

    // 1. Numero linea a sinistra con aesys-14x24m.otf (centrato verticalmente)
    const cleanLine = (line || "").trim().toUpperCase();
    const lineBox = { x: 0, y: 0, w: leftUnits * scale, h: rows * scale };
    const lineScaleX = cleanLine.length >= 3 ? 0.78 : (cleanLine.length === 2 ? 0.92 : 1.0);
    drawDirectFont(cleanLine, lineBox, "Aesys14x24M", 24 * scale, lineH * scale, lineScaleX, "center");

    // 2. Area destra
    if (!isRearOnly) {
        const rightX = (leftUnits + 3) * scale;
        const rightW = (cols - leftUnits - 3) * scale;

        if (layout === "2row_ticker") {
            const destBox = { x: rightX, y: 0, w: rightW, h: 24 * scale };
            const tickBox = { x: rightX, y: 24 * scale, w: rightW, h: (rows - 24) * scale };

            const d1 = dest1.toUpperCase();
            const spec = resolveDestSpec(destFont, d1, layout);
            drawDirectFont(d1, destBox, spec.family, spec.nativeUnits * scale, spec.targetUnits * scale, spec.scaleX, "center");
            drawDirectTicker(ticker, tickBox, state.scrollOffset, scale);

        } else if (layout === "2row_16x16") {
            const row1Box = { x: rightX, y: 0, w: rightW, h: 16 * scale };
            const row2Box = { x: rightX, y: 16 * scale, w: rightW, h: 16 * scale };

            const d1 = dest1.toUpperCase();
            const d2 = dest2.toUpperCase();
            const s1 = resolveDestSpec(destFont, d1, layout);
            const s2 = resolveDestSpec(destFont, d2, layout);
            drawDirectFont(d1, row1Box, s1.family, s1.nativeUnits * scale, s1.targetUnits * scale, s1.scaleX, "center");
            drawDirectFont(d2, row2Box, s2.family, s2.nativeUnits * scale, s2.targetUnits * scale, s2.scaleX, "center");

        } else if (layout === "3row_ticker") {
            const row1Box = { x: rightX, y: 0, w: rightW, h: 11 * scale };
            const row2Box = { x: rightX, y: 11 * scale, w: rightW, h: 11 * scale };
            const tickBox = { x: rightX, y: 23 * scale, w: rightW, h: (rows - 23) * scale };

            const d1 = dest1.toUpperCase();
            const d2 = dest2.toUpperCase();
            const s1 = resolveDestSpec(destFont, d1, layout);
            const s2 = resolveDestSpec(destFont, d2, layout);
            drawDirectFont(d1, row1Box, s1.family, s1.nativeUnits * scale, s1.targetUnits * scale, s1.scaleX, "center");
            drawDirectFont(d2, row2Box, s2.family, s2.nativeUnits * scale, s2.targetUnits * scale, s2.scaleX, "center");
            drawDirectTicker(ticker, tickBox, state.scrollOffset, scale);

        } else {
            const destBox = { x: rightX, y: 2 * scale, w: rightW, h: 28 * scale };
            const d1 = dest1.toUpperCase();
            const spec = resolveDestSpec(destFont, d1, layout);
            drawDirectFont(d1, destBox, spec.family, spec.nativeUnits * scale, Math.max(24, spec.targetUnits) * scale, spec.scaleX, "center");
        }
    }
}

function syncFromOmsi() {
    if (!isOmsi || !window.omsi) return;
    const veh = window.omsi.vehicle || {};
    const activeLine = String(veh.line || veh.routeLine || state.line).trim();
    const activeDest = String(veh.terminus || veh.destination || state.dest1).trim();

    const keyByDest = Object.keys(savedStyles).find(
        k => savedStyles[k].dest1.toUpperCase() === activeDest.toUpperCase() && savedStyles[k].line.toUpperCase() === activeLine.toUpperCase()
    );
    if (keyByDest) {
        Object.assign(state, savedStyles[keyByDest]);
    } else {
        state.line = activeLine;
        state.dest1 = activeDest;
    }
}

let lastTs = 0;
function tick(ts) {
    if (!lastTs) lastTs = ts;
    const dt = (ts - lastTs) / 1000;
    lastTs = ts;

    if (isOmsi) syncFromOmsi();
    if (state.layout.endsWith("_ticker")) {
        state.scrollOffset += state.speed * dt;
    }
    renderDisplay();
    requestAnimationFrame(tick);
}

if (!isOmsi) {
    const bind = (id, prop, parse = v => v) => {
        const el = document.getElementById(id);
        el.addEventListener("input", () => {
            state[prop] = parse(el.value);
            if (id === "rngExpand") {
                document.getElementById("lblExpand").textContent = (state.expand / 100).toFixed(2);
            }
            renderDisplay();
        });
    };

    const syncInputsFromState = () => {
        document.getElementById("selMatrix").value = `${state.cols}x${state.rows}`;
        document.getElementById("inpLine").value = state.line;
        document.getElementById("selLineHeight").value = state.lineH;
        document.getElementById("inpLineCols").value = state.lineCols;
        document.getElementById("selLayout").value = state.layout;
        document.getElementById("selDestFont").value = state.destFont;
        document.getElementById("inpDest1").value = state.dest1;
        document.getElementById("inpDest2").value = state.dest2;
        document.getElementById("rngExpand").value = state.expand;
        document.getElementById("lblExpand").textContent = (state.expand / 100).toFixed(2);
        document.getElementById("selCondHeight").value = state.condH;
        document.getElementById("inpTicker").value = state.ticker;
        document.getElementById("selTickerFont").value = state.tickerFont || "AesysLowercase8";
    };

    bind("inpLine", "line");
    bind("selLineHeight", "lineH", Number);
    bind("inpLineCols", "lineCols", Number);
    bind("selLayout", "layout");
    bind("selDestFont", "destFont");
    bind("inpDest1", "dest1");
    bind("inpDest2", "dest2");
    bind("rngExpand", "expand", Number);
    bind("selCondHeight", "condH", Number);
    bind("inpTicker", "ticker");
    bind("selTickerFont", "tickerFont");
    bind("rngSpeed", "speed", Number);
    bind("selColor", "color");
    bind("rngGlow", "glow", Number);

    document.getElementById("selMatrix").addEventListener("change", e => {
        const [c, r] = e.target.value.split("x").map(Number);
        state.cols = c;
        state.rows = r;
        state.lineCols = Math.max(18, Math.round(c * 0.16));
        document.getElementById("inpLineCols").value = state.lineCols;
        renderDisplay();
    });

    document.getElementById("btnLoadFonts").addEventListener("click", () => {
        document.getElementById("fileFonts").click();
    });

    document.getElementById("fileFonts").addEventListener("change", async e => {
        for (const f of e.target.files) {
            await registerUploadedOtf(f);
        }
        updateFontStatusUI();
        renderDisplay();
    });

    document.querySelectorAll("#quickPresets button").forEach(btn => {
        btn.addEventListener("click", () => {
            const p = savedStyles[btn.dataset.preset];
            if (p) {
                Object.assign(state, structuredClone(p));
                state.scrollOffset = 0;
                syncInputsFromState();
                renderDisplay();
            }
        });
    });

    document.getElementById("btnSavePreset").addEventListener("click", () => {
        const key = `${state.line}_${state.dest1}`.replace(/\s+/g, "_");
        savedStyles[key] = {
            cols: state.cols,
            rows: state.rows,
            line: state.line,
            lineH: state.lineH,
            lineCols: state.lineCols,
            layout: state.layout,
            destFont: state.destFont,
            dest1: state.dest1,
            dest2: state.dest2,
            ticker: state.ticker,
            tickerFont: state.tickerFont,
            expand: state.expand,
            condH: state.condH
        };
        localStorage.setItem("aesys_modena_direct_v4", JSON.stringify(savedStyles));
        alert(`Stile salvato per "${state.line} - ${state.dest1}"!`);
    });

    document.getElementById("btnExportJson").addEventListener("click", () => {
        const blob = new Blob([JSON.stringify(savedStyles, null, 2)], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "aesys_stili_modena.json";
        a.click();
    });

    document.getElementById("btnImportJson").addEventListener("click", () => {
        document.getElementById("fileJson").click();
    });

    document.getElementById("fileJson").addEventListener("change", e => {
        const file = e.target.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = () => {
            savedStyles = JSON.parse(reader.result);
            localStorage.setItem("aesys_modena_direct_v4", JSON.stringify(savedStyles));
            alert("Stili JSON importati correttamente.");
        };
        reader.readAsText(file);
    });

    document.getElementById("btnExportPng").addEventListener("click", () => {
        const a = document.createElement("a");
        a.href = canvas.toDataURL("image/png");
        a.download = `veletta_${state.line}_${state.dest1.replace(/\s+/g, "_")}.png`;
        a.click();
    });
}

if (typeof window.omsi === "object") {
    window.omsi.update = () => syncFromOmsi();
}

checkAndLoadFonts();
requestAnimationFrame(tick);