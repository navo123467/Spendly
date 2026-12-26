(() => {
    const storageKey = 'spendly.displayCurrency';
    const currencySelect = document.getElementById('currency-selector');
    const supportedCurrencies = new Set(
        [...currencySelect.options].map(option => option.value)
    );
    let selectedCurrency = localStorage.getItem(storageKey) || 'USD';

    function formatCurrency(amount, options = {}) {
        const numericAmount = Number(amount);
        if (!Number.isFinite(numericAmount)) {
            throw new TypeError('Currency amounts must be finite numbers.');
        }

        return new Intl.NumberFormat(undefined, {
            style: 'currency',
            currency: selectedCurrency,
            ...options
        }).format(numericAmount);
    }

    function updateCurrencyDisplay() {
        currencySelect.value = selectedCurrency;
        document.querySelectorAll('[data-currency-amount]').forEach(element => {
            const amount = Number(element.dataset.currencyAmount);
            const prefix = element.dataset.currencyPrefix || '';
            element.textContent = `${prefix}${formatCurrency(amount)}`;
        });
        document.querySelectorAll('[data-currency-code]').forEach(element => {
            element.textContent = selectedCurrency;
        });
    }

    function applyCurrency(currency, persist) {
        if (!supportedCurrencies.has(currency)) {
            throw new RangeError(`Unsupported display currency: ${currency}`);
        }
        selectedCurrency = currency;
        if (persist) localStorage.setItem(storageKey, currency);
        updateCurrencyDisplay();
        window.dispatchEvent(new CustomEvent('spendly:currencychange'));
    }

    if (!supportedCurrencies.has(selectedCurrency)) {
        throw new RangeError(`Unsupported saved display currency: ${selectedCurrency}`);
    }

    window.spendlyCurrency = {
        format: formatCurrency,
        get code() {
            return selectedCurrency;
        }
    };

    currencySelect.addEventListener('change', () => {
        applyCurrency(currencySelect.value, true);
    });

    window.addEventListener('storage', event => {
        if (event.key !== storageKey && event.key !== null) return;
        applyCurrency(event.key === null || event.newValue === null ? 'USD' : event.newValue, false);
    });

    updateCurrencyDisplay();
})();
