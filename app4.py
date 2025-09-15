#!/usr/bin/env python3
import subprocess
import time
import requests
import socket
import json
from flask import Flask, render_template_string, request, jsonify

app = Flask(__name__)

# --- Fonction pour lancer Ollama ---
def start_ollama():
    try:
        requests.get("http://localhost:11434/api/tags", timeout=2)
        print("✅ Ollama est déjà lancé")
    except:
        print("🚀 Démarrage d’Ollama...")
        subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(10):
            try:
                requests.get("http://localhost:11434/api/tags", timeout=2)
                print("✅ Ollama est prêt sur le port 11434")
                return
            except:
                time.sleep(1)
        print("⚠️ Impossible de joindre Ollama après 10s")

# --- Fonction pour récupérer ton IP locale ---
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

# --- Route pour lister les modèles disponibles ---
@app.route("/get_models", methods=["GET"])
def get_models():
    try:
        res = requests.get("http://localhost:11434/api/tags")
        models = [model["name"] for model in res.json().get("models", [])]
        return jsonify({"models": models})
    except Exception as e:
        return jsonify({"error": f"Erreur Ollama: {e}"}), 500

# --- Page HTML ---
html_page = """
<!DOCTYPE html>
<html>
<head>
    <title>Chat avec Ollama</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
            color: #333;
        }
        .container {
            max-width: 800px;
            margin: 0 auto;
            background-color: white;
            border-radius: 10px;
            box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);
            padding: 20px;
        }
        h2 {
            text-align: center;
            color: #444;
        }
        #chat {
            height: 400px;
            overflow-y: auto;
            border: 1px solid #ddd;
            border-radius: 5px;
            padding: 15px;
            margin-bottom: 15px;
            background-color: #f9f9f9;
        }
        .message {
            margin-bottom: 10px;
            padding: 8px 12px;
            border-radius: 18px;
            max-width: 70%;
            word-wrap: break-word;
        }
        .user-message {
            background-color: #007bff;
            color: black;
            margin-left: auto;
            text-align: right;
        }
        .ollama-message {
            background-color: #e9ecef;
            color: #333;
            margin-right: auto;
        }
        .input-area {
            display: flex;
            gap: 10px;
        }
        #message {
            flex: 1;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 5px;
            font-size: 16px;
        }
        button {
            padding: 10px 20px;
            background-color: #007bff;
            color: white;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 16px;
        }
        button:hover {
            background-color: #0056b3;
        }
        select {
            padding: 8px;
            border-radius: 5px;
            border: 1px solid #ddd;
            margin-bottom: 10px;
            width: 100%;
            font-size: 16px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h2>Chat Ollama</h2>
        <div>
            <label for="model_select">Choisis un modèle :</label>
            <select id="model_select"></select>
        </div>
        <div id="chat"></div>
        <div class="input-area">
            <input type="text" id="message" placeholder="Écris ton message...">
            <button onclick="sendMessage()">Envoyer</button>
        </div>
    </div>
    <script>
        async function loadModels() {
            let response = await fetch("/get_models");
            let data = await response.json();
            let select = document.getElementById("model_select");
            data.models.forEach(model => {
                let option = document.createElement("option");
                option.value = model;
                option.text = model;
                select.appendChild(option);
            });
        }
        async function sendMessage() {
            let msg = document.getElementById("message").value;
            let model = document.getElementById("model_select").value;
            if (!msg.trim()) return;
            // Ajoute le message de l'utilisateur
            let chatDiv = document.getElementById("chat");
            chatDiv.innerHTML += `
                <div class="message user-message">
                    <b>Toi :</b> ${msg}
                </div>
            `;
            document.getElementById("message").value = "";
            chatDiv.scrollTop = chatDiv.scrollHeight;
            // Envoie la requête
            let response = await fetch("/send_message", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({message: msg, model: model})
            });
            let data = await response.json();
            // Ajoute la réponse d'Ollama
            chatDiv.innerHTML += `
                <div class="message ollama-message">
                    <b>Ollama (${model}) :</b> ${data.reply}
                </div>
            `;
            chatDiv.scrollTop = chatDiv.scrollHeight;
        }
        // Permet d'envoyer avec la touche Entrée
        document.getElementById("message").addEventListener("keypress", function(e) {
            if (e.key === "Enter") {
                sendMessage();
            }
        });
        window.onload = loadModels;
    </script>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(html_page)

@app.route("/send_message", methods=["POST"])
def send_message():
    user_msg = request.json.get("message", "")
    model = request.json.get("model", "gpt-oss:20b")  # Modèle par défaut
    try:
        res = requests.post(
            "http://localhost:11434/api/generate",
            json={"model": model, "prompt": user_msg},
            stream=True
        )
        reply = ""
        for line in res.iter_lines():
            if not line:
                continue
            try:
                j = json.loads(line.decode("utf-8"))
                if "response" in j:
                    reply += j["response"]
                if j.get("done", False):
                    break
            except json.JSONDecodeError:
                continue
        if not reply.strip():
            reply = "⚠️ Pas de réponse d’Ollama"
    except Exception as e:
        reply = f"Erreur Ollama: {e}"
    return jsonify({"reply": reply})

if __name__ == "__main__":
    start_ollama()
    ip = get_local_ip()
    print(f"🌍 Accède à ton chat depuis ce PC : https://127.0.0.1:8000")
    print(f"📱 Accède depuis un autre appareil : https://{ip}:8000")
    app.run(
        host="0.0.0.0",
        port=8000,
        debug=True,
        ssl_context=('cert.pem', 'key.pem')
    )
