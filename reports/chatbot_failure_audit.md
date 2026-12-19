# SmartPYQ chatbot audit — API failure handling (live)

Run at: 2026-12-19T02:58:24.219913+00:00
Two throwaway local backends using the real code and a copy of the local study database:
- Server A `http://127.0.0.1:8001`: no AI provider keys configured
- Server B `http://127.0.0.1:8002`: invalid AI keys (provider calls fail)

Result: **12/12 passed**

| Id | Server | Scenario | Endpoint | Input | Expected | Actual (excerpt) | HTTP | Latency | Result | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | A | No AI keys: health check | GET /health | - | Server starts and reports healthy without AI keys | {"status": "healthy", "version": "1.0.0", "environment": "development", "service": "smartpyq-api"} | 200 | 2.3s | PASS | - |
| F2 | A | No AI keys: general doubt (chat/ask) | POST /api/v1/chat/ask | What is a Nash equilibrium? | Friendly error frame 'The AI service is not configured right now', no crash, no answer text |  | 200 | 2.0s | PASS | - |
| F3 | A | No AI keys: PYQ paper search still works | POST /api/v1/assistant/stream | Show me Computer Science papers for semester 5 | Real Computer Science papers returned from DB + deterministic summary + notice 'AI provider not configured.' | Library search for: semester=sem5, subject=Computer Science. I found 3 approved paper(s) in the library: - Com | 200 | 2.1s | PASS | - |
| F4 | A | No AI keys: repeated-question analysis still works | POST /api/v1/assistant/stream | List the repeated questions in Computer Science. | Real repeated groups from DB + deterministic summary + 'not configured' notice | Library search for: subject=Computer Science. I found 3 approved paper(s) in the library: - Computer Science — | 200 | 2.1s | PASS | - |
| F5 | A | No AI keys: exam answer generation | POST /api/v1/assistant/answers | Define DBMS. (2 marks) | HTTP 200 JSON with available=false and friendly 'not configured' message | The AI answer service is not configured. The papers and repeated questions still work. | 200 | 1.9s | PASS | - |
| F6 | A | No AI keys: PDF with supplied answer | POST /api/v1/assistant/report | 1 question with a supplied answer | PDF still builds with the supplied answer (no AI needed) | SmartPYQ Study Report Page 1 SmartPYQ DBMS - define DBMS AI Study Report Semester: sem5 Subject: Computer Scie | 200 | 25.6s | PASS | - |
| F7 | A | No AI keys: PDF with a missing answer | POST /api/v1/assistant/report | 1 question without an answer | PDF builds with 'Answer not generated in this session.' and a note | SmartPYQ Study Report Page 1 SmartPYQ DBMS - indexing AI Study Report Semester: sem5 Subject: Computer Science | 200 | 23.1s | PASS | - |
| F8 | B | Invalid AI keys: general doubt (chat/ask) | POST /api/v1/chat/ask | What is a Nash equilibrium? | Friendly error frame 'Something went wrong while generating the answer', no stack trace, no key leak |  | 200 | 6.0s | PASS | - |
| F9 | B | Invalid AI keys: PYQ paper search | POST /api/v1/assistant/stream | Show me Computer Science papers for semester 5 | HTTP 200, real CS papers returned from DB, non-empty fallback text, done frame, no stack trace or key leak | Library search for: semester=sem5, subject=Computer Science. I found 3 approved paper(s) in the library: - Com | 200 | 3.0s | PASS | - |
| F10 | B | Invalid AI keys: general question via assistant | POST /api/v1/assistant/stream | Explain photosynthesis in simple terms. | HTTP 200, done frame, non-empty fallback text, no stack trace or key leak | Library search for: no academic context yet. No approved paper matches these details in the current library. T | 200 | 3.8s | PASS | - |
| F11 | B | Invalid AI keys: exam answer generation | POST /api/v1/assistant/answers | Define DBMS. (2 marks) | HTTP 200 JSON with available=false and a friendly failure message | The AI could not write the answers. Please try again. | 200 | 1.7s | PASS | - |
| F12 | B | Invalid AI keys: PDF with a missing answer | POST /api/v1/assistant/report | 1 question without an answer | PDF still builds with the placeholder and note (no crash) | SmartPYQ Study Report Page 1 SmartPYQ DBMS - indexing AI Study Report Semester: sem5 Subject: Computer Science | 200 | 17.7s | PASS | - |
