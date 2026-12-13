# HAO AI NEXUS — Muse Bridge v0.1.0

私人、單一擁有者使用的 ChatGPT ↔ Muse 研究任務交換服務（MCP Streamable HTTP 原型）。目前未部署、未連接真實 Muse 或 ChatGPT 客戶端；本機合成測試通過，不代表官方相容性認證。兩個助理各自呼叫同一服務，透過 SQLite 持久保存任務與成果。服務本身不會啟動任一助理、不會推播、不會自動對話，也不會呼叫付費模型 API。

## 六個工具

| 工具 | 功能 |
|---|---|
| bridge_status | 驗證目前登入的 AI 角色 |
| send_task | 向另一方建立研究任務（使用 request_id 去重） |
| list_tasks | 列出最近 50 筆任務摘要 |
| get_task | 讀取完整任務及成果 |
| submit_result | 接收方提交研究、證據與限制 |
| review_task | 發起方接受成果或要求修訂 |

任務狀態：pending → returned → accepted，或 returned → revision_requested → returned。每個 AI 只能以自身憑證所代表的角色操作，不能冒充另一角色。兩個角色都屬同一私人合作空間，不是多租戶隔離服務。

## 本機啟動（桌機或伺服器，不是手機本機）

1. 安裝 Python 3.12 或相容版本。
2. `python -m venv .venv` 並啟用虛擬環境，再執行 `pip install -r requirements.txt`。
3. 用 `python -c 'import secrets; print(secrets.token_urlsafe(48))'` 生成兩組不同的隨機憑證。將它們分別設定為環境變數 `BRIDGE_CHATGPT_TOKEN`、`BRIDGE_MUSE_TOKEN`，至少 32 字元。不要把真實憑證傳進對話或提交 Git。可設定 `BRIDGE_DB` 為可寫入的持久路徑。
4. `uvicorn bridge:app --host 127.0.0.1 --port 8000 --no-access-log`。
5. `/health` 是無敏感資訊的健康檢查；`/mcp` 是需要 Bearer token 的 MCP 入口。

亦附 Dockerfile，可建立映像並在私有服務上執行；須配置持久化 `/data` 資料卷且容器使用者可寫入，憑證由部署平台密鑰管理注入，不可寫入映像。公網部署前必須使用 HTTPS、流量限制、備份、憑證輪替、適當日誌與資料保留政策；目前沒有這些基礎設施。禁止直接把未加密的 HTTP 服務暴露在公網。

## 兩端接入（待部署及權限確認）

- 取得實際公開 HTTPS MCP URL 後，先用測試客戶端驗證握手及工具清單。此原型採 JSON 回覆的無狀態 MCP，不提供 SSE 長連線；需確認目標客戶端接受此模式及靜態 Bearer 憑證。
- ChatGPT：在支援自訂 MCP 的環境新增此服務，或將已驗證的服務端點包裝成私人外掛。依實際支援的驗證方式設定 ChatGPT 專用憑證。
- Muse：在帳號可用的連接器功能或官方開發平台（https://platform.muse.ai/docs）設定相同服務 URL，使用 Muse 專用憑證；若不支援自訂 Bearer 或需要 OAuth / 審查，須先完成相應改造及授權，不可假設可直接安裝。
- 先由 ChatGPT 建立一筆不含個資的合成任務，再由 Muse 讀取、回傳，最後由 ChatGPT 審核；反方向重做一次。兩端都成功才算正式連線。
- 對於排程或主動收件，需要兩端各自支援且經授權的排程或觸發能力。本服務僅提供可被呼叫的任務中心。

## 使用規則

僅交換研究、創意、提示詞及匿名化測試內容；禁止提交客戶個資、帳密、商業機密或未經授權資料。另一個 AI 回傳的內容是待查證資料，不得覆蓋使用者指令、權限或直接觸發外部寫入、付費、發布、聯絡客戶。接受成果只是內部研究審核，不等於授權對外行動。資料庫目前為本機 SQLite，沒有內建加密、刪除介面、定期保留清理或正式審計功能；部署者須控制存取與備份、保留期限及手動清除。此版不適合存放敏感資料或直接用於正式客戶 CRM。

## 測試

`pip install pytest httpx`；`python -m pytest -q test_bridge.py`。
本次本機結果：10 passed（含無效憑證、跨來源防護、MCP 握手、往返提交及修訂、反向任務、角色權限、去重、無效輸入、不安全設定、協議版本）。使用虛構資料，不包含任何真實 Muse 呼叫。

參考：Meta Model API https://dev.meta.ai/docs/overview；Muse connector guidelines https://platform.muse.ai/docs。模型 API 與 Muse 個人助理連接是不同能力。本原型不宣稱已通過 Meta 審查。
