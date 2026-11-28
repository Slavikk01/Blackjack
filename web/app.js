"use strict";

const byId = (id) => document.getElementById(id);
const gameButtons = document.querySelectorAll("[data-game]");
const actionButtons = document.querySelectorAll("[data-action]");
const suitNames = { "♠": "піки", "♥": "чирви", "♦": "бубни", "♣": "трефи" };
let state;
let busy = false;

function renderCards(id, cards) {
    const list = byId(id);
    list.replaceChildren();
    if (cards.length === 0) {
        const empty = document.createElement("li");
        empty.className = "empty";
        empty.textContent = "Карт ще немає";
        list.append(empty);
    }
    for (const card of cards) {
        const item = document.createElement("li");
        item.className = "card";
        if (card === null) {
            item.classList.add("back");
            item.setAttribute("aria-label", "Закрита карта");
        } else {
            const rank = card.slice(0, -1);
            const suit = card.slice(-1);
            const symbol = document.createElement("span");
            symbol.className = "suit";
            symbol.textContent = suit;
            item.classList.toggle("red", suit === "♥" || suit === "♦");
            item.setAttribute("aria-label", `${rank}, ${suitNames[suit] ?? suit}`);
            item.append(rank, symbol);
        }
        list.append(item);
    }
}

function updateButtons() {
    for (const button of actionButtons) {
        const action = button.dataset.action;
        const isBlackjack = button.closest("section").id === "blackjack";
        button.disabled = busy || !state || (isBlackjack &&
            (action === "deal" ? state.blackjack.active : !state.blackjack.active));
    }
    if (state) {
        const betInput = byId("bet");
        betInput.disabled = busy || state.blackjack.active;
        betInput.max = state.blackjack.money;
    }
    byId("retry").disabled = busy;
}

function render() {
    const { blackjack, rps } = state;
    byId("round").textContent = blackjack.round ? `Раунд ${blackjack.round}` : "";
    byId("player-score").textContent = blackjack.playerScore ?? "";
    byId("dealer-score").textContent = blackjack.dealerScore ?? "";
    byId("blackjack-result").textContent = blackjack.result;
    byId("blackjack-wins").textContent = blackjack.scores.wins;
    byId("blackjack-draws").textContent = blackjack.scores.draws;
    byId("blackjack-losses").textContent = blackjack.scores.losses;
    byId("blackjack-money").textContent = blackjack.money;
    byId("blackjack-bet").textContent = blackjack.bet || "—";
    byId("bet").max = blackjack.money;
    if (!blackjack.active) {
        const betInput = byId("bet");
        if (Number(betInput.value) > blackjack.money) {
            betInput.value = blackjack.money > 0 ? String(blackjack.money) : "";
        }
    }
    renderCards("player-cards", blackjack.playerCards);
    renderCards("dealer-cards", blackjack.dealerCards);
    byId("rps-player").textContent = rps.scores[0];
    byId("rps-computer").textContent = rps.scores[1];
    byId("rps-draws").textContent = rps.draws;
    byId("rps-result").textContent = rps.result;
}

async function request(game, action) {
    if (busy) return;
    busy = true;
    updateButtons();
    try {
        const response = game
            ? await fetch(`/api/${game}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    action,
                    bet: game === "blackjack" && action === "deal"
                        ? Number(byId("bet").value)
                        : undefined,
                }),
            })
            : await fetch("/api/state");
        const data = await response.json();
        if (!response.ok) {
            byId("error").textContent = data.error || "Запит завершився помилкою.";
        } else {
            state = data;
            render();
            byId("error").textContent = "";
        }
    } catch {
        byId("error").textContent = "Не вдалося отримати стан гри. Перевірте, чи запущено сервер.";
    } finally {
        const hasError = Boolean(byId("error").textContent);
        byId("error").hidden = !hasError;
        byId("retry").hidden = !hasError;
        if (hasError) state = undefined;
        busy = false;
        updateButtons();
    }
}

for (const button of gameButtons) {
    button.addEventListener("click", () => {
        for (const gameButton of gameButtons) {
            const selected = gameButton === button;
            gameButton.setAttribute("aria-pressed", String(selected));
            byId(gameButton.dataset.game).hidden = !selected;
        }
    });
}

for (const button of actionButtons) {
    button.addEventListener("click", () => request(button.closest("section").id, button.dataset.action));
}
byId("retry").addEventListener("click", () => request());
request();
