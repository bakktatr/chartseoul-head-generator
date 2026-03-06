document.addEventListener("DOMContentLoaded", () => {
  const statusBadge = document.getElementById("status-badge");
  const contentInput = document.getElementById("content-input");
  const styleNote = document.getElementById("style-note");
  const generateBtn = document.getElementById("generate-btn");
  const regenerateBtn = document.getElementById("regenerate-btn");
  const resultSection = document.getElementById("result-section");
  const resultText = document.getElementById("result-text");
  const copyBtn = document.getElementById("copy-btn");

  // 이전 저장 데이터 정리
  localStorage.removeItem("intro-generator-save");

  // ===== 상태 확인 =====
  async function checkStatus() {
    try {
      const res = await fetch("/api/status");
      const data = await res.json();

      if (data.ready) {
        if (statusBadge) {
          statusBadge.textContent = `학습 데이터: ${data.intro_count}개 도입부`;
          statusBadge.className = "badge ready";
        }
        generateBtn.disabled = false;
      } else {
        if (statusBadge) {
          statusBadge.textContent = "데이터 없음";
          statusBadge.className = "badge empty";
        }
        generateBtn.disabled = true;
      }
    } catch {
      if (statusBadge) {
        statusBadge.textContent = "서버 연결 실패";
        statusBadge.className = "badge empty";
      }
    }
  }

  // ===== 도입부 생성 =====
  async function generate() {
    const content = contentInput.value.trim();
    if (!content) {
      alert("본문 내용을 입력해주세요.");
      return;
    }

    generateBtn.classList.add("is-loading");
    generateBtn.disabled = true;
    regenerateBtn.hidden = true;

    try {
      const res = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          content,
          style_note: styleNote.value.trim(),
        }),
      });

      const data = await res.json();

      if (res.ok) {
        resultText.textContent = data.intro;
        resultSection.hidden = false;
        resultSection.classList.add("fade-in");
        regenerateBtn.hidden = false;

        // 결과로 스크롤
        resultSection.scrollIntoView({ behavior: "smooth", block: "start" });
      } else {
        alert(`오류: ${data.detail}`);
      }
    } catch (e) {
      alert(`오류: ${e.message}`);
    }

    generateBtn.classList.remove("is-loading");
    generateBtn.disabled = false;
  }

  generateBtn.addEventListener("click", generate);
  regenerateBtn.addEventListener("click", generate);

  // Ctrl+Enter로 생성
  contentInput.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      if (!generateBtn.disabled) generate();
    }
  });

  // ===== 복사 =====
  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(resultText.textContent);
      const original = copyBtn.textContent;
      copyBtn.textContent = "✅ 복사됨!";
      setTimeout(() => (copyBtn.textContent = original), 2000);
    } catch {
      const range = document.createRange();
      range.selectNode(resultText);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      document.execCommand("copy");
    }
  });

  // ===== 초기화 =====
  checkStatus();
});
