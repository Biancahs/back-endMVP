from flask import Flask, request, jsonify
from flask_cors import CORS
from flasgger import Swagger
import database

app = Flask(__name__)
CORS(app)

swagger_config = {
    "headers": [],
    "specs": [
        {
            "endpoint": 'apispec',
            "route": '/apispec.json',
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/apidocs/"
}

template = {
    "swagger": "2.0",
    "info": {
        "title": "API de Controle de Gastos Pessoais",
        "description": "API RESTful em Python com Flask e SQLite para gerenciamento de finanças pessoais.",
        "version": "1.0.0"
    }
}

swagger = Swagger(app, config=swagger_config, template=template)

database.init_db()

@app.route('/gasto', methods=['POST'])
def cadastrar_gasto():
    """
    Cadastra um novo gasto financeiro.
    ---
    tags:
      - Gastos
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - descricao
            - valor
            - essencial
            - data
          properties:
            descricao:
              type: string
              example: "Supermercado Semanal"
            valor:
              type: number
              example: 185.50
            essencial:
              type: string
              example: "Sim"
            data:
              type: string
              example: "2026-12-09"
    responses:
      201:
        description: Gasto cadastrado com sucesso.
      400:
        description: Dados inválidos ou incorretos.
    """
    dados = request.get_json()
    if not dados:
        return jsonify({"erro": "Requisição inválida. Envie um payload JSON."}), 400

    descricao = dados.get("descricao")
    valor = dados.get("valor")
    essencial = dados.get("essencial", "Sim")
    data_gasto = dados.get("data")

    if not descricao or valor is None or not data_gasto:
        return jsonify({"erro": "Campos 'descricao', 'valor' e 'data' são obrigatórios."}), 400

    try:
        if isinstance(valor, str):
            valor_str = valor.strip()
            if ',' in valor_str:
                valor_str = valor_str.replace('.', '').replace(',', '.')
            valor_float = float(valor_str)
        else:
            valor_float = float(valor)

        if valor_float <= 0:
            return jsonify({"erro": "O valor do gasto deve ser maior que zero."}), 400
    except (ValueError, TypeError):
        return jsonify({"erro": "O campo 'valor' deve ser um número válido."}), 400

    conn = database.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO gastos (descricao, valor, essencial, data) VALUES (?, ?, ?, ?)",
        (descricao, valor_float, essencial, data_gasto)
    )
    conn.commit()
    novo_id = cursor.lastrowid
    conn.close()

    return jsonify({
        "mensagem": "Gasto cadastrado com sucesso!",
        "gasto": {
            "id": novo_id,
            "descricao": descricao,
            "valor": valor_float,
            "essencial": essencial,
            "data": data_gasto
        }
    }), 201

@app.route('/gastos', methods=['GET'])
def buscar_gastos():
    """
    Retorna a lista de todos os gastos cadastrados e o resumo financeiro acumulado.
    ---
    tags:
      - Gastos
    responses:
      200:
        description: Lista de gastos e totais calculados retornados com sucesso.
    """
    conn = database.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, descricao, valor, essencial, data, data_criacao FROM gastos ORDER BY data DESC")
    linhas = cursor.fetchall()
    conn.close()

    lista_gastos = [dict(linha) for linha in linhas]
    
    total_geral = sum(g["valor"] for g in lista_gastos)
    total_essencial = sum(g["valor"] for g in lista_gastos if g["essencial"] == "Sim")
    total_nao_essencial = sum(g["valor"] for g in lista_gastos if g["essencial"] == "Não")

    return jsonify({
        "quantidade": len(lista_gastos),
        "total_geral": round(total_geral, 2),
        "total_essencial": round(total_essencial, 2),
        "total_nao_essencial": round(total_nao_essencial, 2),
        "gastos": lista_gastos
    }), 200

@app.route('/gasto/<int:gasto_id>', methods=['GET'])
def buscar_gasto(gasto_id):
    """
    Busca os detalhes de um gasto específico pelo ID.
    ---
    tags:
      - Gastos
    parameters:
      - name: gasto_id
        in: path
        type: integer
        required: true
        description: ID único do gasto a ser buscado.
    responses:
      200:
        description: Dados do gasto retornado.
      404:
        description: Gasto não encontrado.
    """
    conn = database.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, descricao, valor, essencial, data, data_criacao FROM gastos WHERE id = ?", (gasto_id,))
    linha = cursor.fetchone()
    conn.close()

    if not linha:
        return jsonify({"erro": f"Gasto com ID {gasto_id} não foi encontrado."}), 404

    return jsonify({"gasto": dict(linha)}), 200

@app.route('/gasto/<int:gasto_id>', methods=['DELETE'])
def deletar_gasto(gasto_id):
    """
    Remove um gasto do banco de dados pelo ID.
    ---
    tags:
      - Gastos
    parameters:
      - name: gasto_id
        in: path
        type: integer
        required: true
        description: ID do gasto a ser excluído.
    responses:
      200:
        description: Gasto deletado com sucesso.
      404:
        description: Gasto não encontrado.
    """
    conn = database.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM gastos WHERE id = ?", (gasto_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"erro": f"Gasto com ID {gasto_id} não encontrado para exclusão."}), 404

    cursor.execute("DELETE FROM gastos WHERE id = ?", (gasto_id,))
    conn.commit()
    conn.close()

    return jsonify({"mensagem": f"Gasto {gasto_id} removido com sucesso!"}), 200

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)
