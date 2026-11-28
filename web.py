import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from game import BlackjackGame
from rock_paper_scissors import RockPaperScissorsGame


ASSETS = Path(__file__).parent / "web"
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


class WebGames:
    def __init__(self):
        self.blackjack = BlackjackGame("Ви")
        self.round = 0
        self.active = False
        self.result = "Роздайте карти, щоб почати."
        self.blackjack_scores = {"wins": 0, "draws": 0, "losses": 0}
        self.rps = RockPaperScissorsGame("Ви")
        self.rps_result = "Оберіть свій хід."

    def play_blackjack(self, action, bet=None):
        game = self.blackjack
        if action == "deal" and not self.active:
            if not isinstance(bet, int) or isinstance(bet, bool):
                raise ValueError("Введіть цілу суму ставки.")
            if not game.player.place_bet(bet):
                raise ValueError("Ставка має бути більшою за 0 і не перевищувати баланс.")
            game.player.reset_hand()
            game.dealer.reset_hand()
            game.deal_initial_cards(silent=True)
            self.round += 1
            self.active = True
            self.result = "Ваш хід."
            if game.player.hand.is_blackjack or game.dealer.hand.is_blackjack:
                self.finish_blackjack()
        elif action == "hit" and self.active:
            hand = game.player.hand
            hand.add_card(game.deck.draw_card())
            if hand.is_bust or hand.score == game.rules.max_score:
                self.finish_blackjack()
        elif action == "stand" and self.active:
            self.finish_blackjack()
        else:
            raise ValueError("Ця дія зараз недоступна.")

    def finish_blackjack(self):
        game = self.blackjack
        player, dealer = game.player, game.dealer
        if not (player.hand.is_blackjack or dealer.hand.is_blackjack or player.hand.is_bust):
            game.dealer_turn()
        winner = game.rules.determine_winner(player, dealer)
        self.active = False
        if winner == "player":
            player.win()
        elif winner == "dealer":
            player.lose()
        elif winner == "blackjack":
            player.win(game.rules.blackjack_payout)
        else:
            player.push()
        score_key = {
            "player": "wins",
            "blackjack": "wins",
            "push": "draws",
            "dealer": "losses",
        }[winner]
        self.blackjack_scores[score_key] += 1
        self.result = {
            "player": "Ви перемогли!",
            "dealer": "Дилер переміг.",
            "push": "Нічия.",
            "blackjack": "Blackjack! Ви перемогли!",
        }[winner]
        if player.hand.is_bust:
            self.result = "Перебір. У вас більше ніж 21."
        elif winner == "dealer" and dealer.hand.is_blackjack:
            self.result = "У дилера Blackjack."

    def play_rps(self, action):
        if action not in ("1", "2", "3"):
            raise ValueError("Оберіть камінь, ножиці або папір.")
        player, computer, result = self.rps.play_round(action)
        outcome = {"draw": "Нічия.", "player": "Ви перемогли!", "computer": "Комп’ютер переміг."}
        self.rps_result = f"Ви — {player}. Комп’ютер — {computer}. {outcome[result]}"

    def state(self):
        player = self.blackjack.player.hand
        dealer = self.blackjack.dealer.hand
        dealer_cards = [str(card) for card in dealer.cards[1:]] if self.active else [
            str(card) for card in dealer.cards
        ]
        if self.active:
            dealer_cards.insert(0, None)
        return {
            "blackjack": {
                "active": self.active,
                "round": self.round,
                "result": self.result,
                "scores": self.blackjack_scores.copy(),
                "money": self.blackjack.player.money,
                "bet": self.blackjack.player.bet,
                "playerCards": [str(card) for card in player.cards],
                "dealerCards": dealer_cards,
                "playerScore": player.score if player.cards else None,
                "dealerScore": dealer.score if dealer.cards and not self.active else None,
            },
            "rps": {
                "scores": [self.rps.scores[name] for name in self.rps.players],
                "draws": self.rps.draws,
                "result": self.rps_result,
            },
        }


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, body, status=200):
        self.respond(status, "application/json", json.dumps(body).encode("utf-8"))

    def do_GET(self):
        if self.path == "/api/state":
            self.send_json(self.server.games.state())
        elif self.path in FILES:
            name, content_type = FILES[self.path]
            self.respond(200, content_type, (ASSETS / name).read_bytes())
        else:
            self.send_error(404)

    def do_POST(self):
        moves = {
            "/api/blackjack": self.server.games.play_blackjack,
            "/api/rps": self.server.games.play_rps,
        }
        if self.path not in moves:
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < size <= 1024:
                raise ValueError
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict) or not isinstance(payload.get("action"), str):
                raise ValueError
        except ValueError:
            self.send_json({"error": "Некоректний запит."}, 400)
            return
        try:
            if self.path == "/api/blackjack":
                moves[self.path](payload["action"], payload.get("bet"))
            else:
                moves[self.path](payload["action"])
        except ValueError as error:
            self.send_json({"error": str(error)}, 400)
            return
        self.send_json(self.server.games.state())


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 8000), Handler) as server:
        server.games = WebGames()
        print("Відкрийте http://127.0.0.1:8000 у браузері.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
