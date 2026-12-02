const DEFAULT_API_URL = 'http://localhost:8000';

async function getApiUrl() {
    return new Promise((resolve) => {
        if (typeof chrome !== 'undefined' && chrome.storage && chrome.storage.sync) {
            chrome.storage.sync.get(['cyberShieldApiUrl'], (result) => {
                resolve(result.cyberShieldApiUrl || DEFAULT_API_URL);
            });
        } else {
            resolve(localStorage.getItem('cyberShieldApiUrl') || DEFAULT_API_URL);
        }
    });
}

async function setApiUrl(url) {
    const cleaned = url.replace(/\/+$/, '');
    return new Promise((resolve) => {
        if (typeof chrome !== 'undefined' && chrome.storage && chrome.storage.sync) {
            chrome.storage.sync.set({ cyberShieldApiUrl: cleaned }, () => resolve(cleaned));
        } else {
            localStorage.setItem('cyberShieldApiUrl', cleaned);
            resolve(cleaned);
        }
    });
}

document.addEventListener('DOMContentLoaded', async () => {
    const toggleBtn = document.getElementById('toggleSettingsBtn');
    const settingsPanel = document.getElementById('settingsPanel');
    const apiUrlInput = document.getElementById('apiUrlInput');
    const saveBtn = document.getElementById('saveSettingsBtn');
    const scanBtn = document.getElementById('scanBtn');
    const inputText = document.getElementById('inputText');
    const resultDiv = document.getElementById('result');

    const currentUrl = await getApiUrl();
    apiUrlInput.value = currentUrl;

    toggleBtn.addEventListener('click', () => {
        const isShown = settingsPanel.style.display === 'block';
        settingsPanel.style.display = isShown ? 'none' : 'block';
    });

    saveBtn.addEventListener('click', async () => {
        const val = apiUrlInput.value.trim() || DEFAULT_API_URL;
        await setApiUrl(val);
        apiUrlInput.value = val;
        saveBtn.textContent = 'Saved!';
        setTimeout(() => {
            saveBtn.textContent = 'Save URL';
            settingsPanel.style.display = 'none';
        }, 1000);
    });

    scanBtn.addEventListener('click', async () => {
        const text = inputText.value.trim();
        if (!text) return;

        scanBtn.disabled = true;
        scanBtn.textContent = 'Analyzing...';
        resultDiv.style.display = 'none';

        const baseUrl = await getApiUrl();
        const endpoint = `${baseUrl}/api/v1/detect/text`;

        try {
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text })
            });

            if (!response.ok) {
                const errData = await response.json().catch(() => ({}));
                throw new Error(errData.detail || `Server returned HTTP ${response.status}`);
            }

            const data = await response.json();
            const isScam = data.prediction === 'scam';
            const riskPct = Math.round((data.risk_score || data.confidence || 0) * 100);
            const firstReason = (data.reasoning && data.reasoning.length > 0) ? data.reasoning[0] : 'Pattern match detected';

            resultDiv.textContent = isScam
                ? `🚨 Warning (${riskPct}% risk): ${firstReason}`
                : `✅ Secure (${riskPct}% risk): ${data.recommendation || 'No obvious threats detected.'}`;

            resultDiv.className = isScam ? 'scam' : 'safe';
            resultDiv.style.display = 'block';
        } catch (err) {
            resultDiv.textContent = `❌ Error: Unable to reach backend at ${baseUrl}. Ensure backend is running.`;
            resultDiv.className = 'scam';
            resultDiv.style.display = 'block';
        } finally {
            scanBtn.disabled = false;
            scanBtn.textContent = 'Analyze Text';
        }
    });
});
