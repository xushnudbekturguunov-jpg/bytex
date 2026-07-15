const panels = document.querySelectorAll(".panel");
const menuItems = document.querySelectorAll(".menu-item");
const sidebar = document.getElementById("sidebar");
const hamburger = document.getElementById("hamburger");
const menuBackdrop = document.getElementById("menu-backdrop");
const sidebarClose = document.getElementById("sidebar-close");

function setMenuOpen(open) {
  if (!sidebar || !hamburger) return;
  sidebar.classList.toggle("open", open);
  hamburger.classList.toggle("active", open);
  hamburger.setAttribute("aria-expanded", open ? "true" : "false");
  document.body.classList.toggle("menu-open", open);
  if (menuBackdrop) {
    menuBackdrop.classList.toggle("active", open);
    menuBackdrop.hidden = !open;
  }
}

function closeMenu() {
  setMenuOpen(false);
}

function toggleMenu() {
  setMenuOpen(!sidebar.classList.contains("open"));
}

if (hamburger) hamburger.addEventListener("click", toggleMenu);
if (sidebarClose) sidebarClose.addEventListener("click", closeMenu);
if (menuBackdrop) menuBackdrop.addEventListener("click", closeMenu);

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  const selecting = document.querySelector(".chat-shell.selecting");
  if (selecting) {
    document.querySelectorAll(".message.selected").forEach((msg) => msg.classList.remove("selected"));
    selecting.classList.remove("selecting");
    const bar = document.getElementById("chat-delete-bar");
    if (bar) bar.hidden = true;
    const count = document.querySelector("[data-selected-count]");
    if (count) count.textContent = "0";
    return;
  }
  closeMenu();
});

window.addEventListener("resize", () => {
  if (window.innerWidth > 940) closeMenu();
});

function exitCourse() {
  const panel = document.getElementById("panel-lessons");
  if (!panel) return;
  panel.classList.remove("course-open");
  document.querySelectorAll("[data-course-board]").forEach((board) => board.classList.remove("active"));
  document.querySelectorAll(".course-card").forEach((card) => card.classList.remove("active"));
  document.querySelectorAll("video[data-course]").forEach((video) => {
    try {
      video.pause();
    } catch {
      /* ignore */
    }
  });
}

function scrollChatToBottom() {
  const box = document.getElementById("chat-messages");
  if (box) box.scrollTop = box.scrollHeight;
}

function showPanel(name) {
  panels.forEach((panel) => panel.classList.toggle("active", panel.id === `panel-${name}`));
  menuItems.forEach((item) => item.classList.toggle("active", item.dataset.panel === name));
  const url = new URL(window.location);
  url.searchParams.set("panel", name);
  window.history.replaceState({}, "", url);
  if (name !== "lessons") exitCourse();
  closeMenu();
  if (name === "chat") requestAnimationFrame(scrollChatToBottom);
}

menuItems.forEach((item) => item.addEventListener("click", () => showPanel(item.dataset.panel)));

const initialPanel = new URLSearchParams(window.location.search).get("panel");
if (initialPanel && document.querySelector(`#panel-${initialPanel}`)) {
  showPanel(initialPanel);
}

const lessonsPanel = document.getElementById("panel-lessons");
const courseCards = document.querySelectorAll(".course-card");
const courseBoards = document.querySelectorAll("[data-course-board]");
const lessonButtons = document.querySelectorAll(".lesson-item");

function showCourse(courseId) {
  const panel = document.getElementById("panel-lessons");
  if (!panel) return;
  panel.classList.add("course-open");
  courseBoards.forEach((board) => board.classList.toggle("active", board.dataset.courseBoard === courseId));
  courseCards.forEach((card) => card.classList.toggle("active", card.dataset.course === courseId));
  window.scrollTo({ top: 0, behavior: "smooth" });

  const firstOpen = document.querySelector(`.lesson-item[data-course="${courseId}"]:not(:disabled)`);
  if (firstOpen) {
    selectLesson(firstOpen);
    return;
  }
  const titleNode = document.querySelector(`#title-${courseId}`);
  const progressNode = document.querySelector(`#progress-${courseId}`);
  const video = document.querySelector(`#video-${courseId}`);
  if (video) video.removeAttribute("src");
  if (titleNode) titleNode.textContent = "Admin dars ko'rishga ruxsat bergandan keyin ochiladi";
  if (progressNode) progressNode.textContent = "Ko'rildi: 0%";
}

courseCards.forEach((card) => card.addEventListener("click", () => showCourse(card.dataset.course)));
document.querySelectorAll("[data-back-courses]").forEach((button) => {
  button.addEventListener("click", exitCourse);
});

function updateHomeworkState(courseId, index, progress, homeworkStatus, grade) {
  const box = document.querySelector(`#homework-${courseId}`);
  if (!box) return;
  const lessonField = box.querySelector("[data-lesson-field]");
  const button = box.querySelector("[data-notify-complete]");
  const status = box.querySelector("[data-homework-status]");
  lessonField.value = index;
  status.textContent = "";
  status.className = "";
  button.disabled = true;
  button.textContent = "90% ko'rilgach xabar yuborish";

  if (grade) {
    status.textContent = `Tasdiqlandi. Baho: ${grade}/10`;
    status.className = "good";
    button.textContent = "Tasdiqlangan";
    return;
  }
  if (homeworkStatus === "pending") {
    status.textContent = "Xabar yuborildi. Admin bahosi kutilmoqda.";
    status.className = "good";
    button.textContent = "Xabar yuborilgan";
    return;
  }
  if (progress >= 90) {
    button.disabled = false;
    button.textContent = "Darsni ko'rib bo'ldim";
    status.textContent = "Dars yetarli ko'rildi. Adminga xabar yuboring.";
    status.className = "good";
  }
}

async function notifyLessonComplete(courseId) {
  const box = document.querySelector(`#homework-${courseId}`);
  if (!box) return;
  const button = box.querySelector("[data-notify-complete]");
  const status = box.querySelector("[data-homework-status]");
  const lessonIndex = box.querySelector("[data-lesson-field]").value;
  button.disabled = true;
  button.textContent = "Yuborilmoqda...";
  try {
    const response = await fetch("/homework/notify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        course_id: courseId,
        lesson_index: Number(lessonIndex),
      }),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok || !result.ok) {
      status.textContent = result.error || "Xabar yuborilmadi. Qayta urinib ko'ring.";
      button.disabled = false;
      button.textContent = "Darsni ko'rib bo'ldim";
      return;
    }
    const activeLesson = document.querySelector(`.lesson-item.active[data-course="${courseId}"]`);
    if (activeLesson) activeLesson.dataset.homework = result.status || "pending";
    updateHomeworkState(
      courseId,
      lessonIndex,
      100,
      result.status || "pending",
      activeLesson?.dataset.grade || ""
    );
    if (activeLesson && !activeLesson.dataset.grade) {
      const small = activeLesson.querySelector("small");
      if (small) small.textContent = "Admin tasdiqlashi kutilmoqda";
    }
  } catch {
    status.textContent = "Xabar yuborilmadi. Internetni tekshiring.";
    button.disabled = false;
    button.textContent = "Darsni ko'rib bo'ldim";
  }
}

function selectLesson(button) {
  if (!button || button.disabled) return;
  const { course, src, title, index, homework, grade } = button.dataset;
  const video = document.querySelector(`#video-${course}`);
  const titleNode = document.querySelector(`#title-${course}`);
  const progressNode = document.querySelector(`#progress-${course}`);
  lessonButtons.forEach((item) => item.classList.toggle("active", item === button));
  video.src = src;
  video.dataset.course = course;
  video.dataset.lessonIndex = index;
  video.dataset.maxPercent = button.dataset.progress || "0";
  video.dataset.allowedTime = "0";
  video.dataset.lastTime = "0";
  video.dataset.watchedSeconds = "0";
  titleNode.textContent = `${index}-dars. ${title}`;
  progressNode.textContent = `Ko'rildi: ${Math.round(Number(video.dataset.maxPercent || 0))}%`;
  updateHomeworkState(course, index, Number(video.dataset.maxPercent || 0), homework, grade);
}

lessonButtons.forEach((button) => button.addEventListener("click", () => selectLesson(button)));

document.querySelectorAll("[data-notify-complete]").forEach((button) => {
  button.addEventListener("click", () => {
    const box = button.closest(".lesson-complete");
    const courseId = box?.querySelector('input[name="course_id"]')?.value;
    if (courseId) notifyLessonComplete(courseId);
  });
});

document.querySelectorAll("video[data-course]").forEach((video) => {
  let lastSent = 0;

  video.addEventListener("contextmenu", (event) => event.preventDefault());
  video.addEventListener("dragstart", (event) => event.preventDefault());

  video.addEventListener("seeking", () => {
    const allowedTime = Number(video.dataset.allowedTime || 0);
    if (video.currentTime > allowedTime + 2) {
      video.currentTime = allowedTime;
    }
  });

  video.addEventListener("timeupdate", () => {
    if (!video.duration || !video.dataset.lessonIndex) return;
    const lastTime = Number(video.dataset.lastTime || 0);
    const currentTime = video.currentTime;
    let watchedSeconds = Number(video.dataset.watchedSeconds || 0);

    if (!video.seeking && currentTime >= lastTime && currentTime - lastTime <= 1.8) {
      watchedSeconds += currentTime - lastTime;
    }

    video.dataset.lastTime = String(currentTime);
    video.dataset.watchedSeconds = String(Math.min(watchedSeconds, video.duration));
    video.dataset.allowedTime = String(Math.max(Number(video.dataset.allowedTime || 0), currentTime));

    const percent = Math.min(100, (Number(video.dataset.watchedSeconds || 0) / video.duration) * 100);
    const maxPercent = Math.max(Number(video.dataset.maxPercent || 0), percent);
    video.dataset.maxPercent = String(maxPercent);

    const course = video.dataset.course;
    const progressNode = document.querySelector(`#progress-${course}`);
    if (progressNode) progressNode.textContent = `Ko'rildi: ${Math.round(maxPercent)}%`;

    const activeLesson = document.querySelector(`.lesson-item.active[data-course="${course}"]`);
    updateHomeworkState(
      course,
      video.dataset.lessonIndex,
      maxPercent,
      activeLesson?.dataset.homework || "",
      activeLesson?.dataset.grade || ""
    );

    if (maxPercent - lastSent >= 5 || maxPercent >= 90) {
      lastSent = maxPercent;
      fetch("/progress", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          course_id: course,
          lesson_index: video.dataset.lessonIndex,
          percent: maxPercent,
        }),
      }).catch(() => {});
    }
  });
});

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const value = button.dataset.copy || "";
    try {
      await navigator.clipboard.writeText(value);
      button.textContent = "Nusxalandi";
      setTimeout(() => {
        button.textContent = "Nusxalash";
      }, 1600);
    } catch {
      button.textContent = value;
    }
  });
});

const chatShell = document.querySelector(".chat-shell.is-admin");
const chatDeleteBar = document.getElementById("chat-delete-bar");
const chatDeleteBtn = document.getElementById("chat-delete-selected");
const chatCancelSelect = document.getElementById("chat-cancel-select");
const chatCountNode = document.querySelector("[data-selected-count]");

function getSelectedMessages() {
  return [...document.querySelectorAll("#chat-messages .message.selected")];
}

function syncChatSelection() {
  const selected = getSelectedMessages();
  if (chatCountNode) chatCountNode.textContent = String(selected.length);
  if (chatShell) chatShell.classList.toggle("selecting", selected.length > 0);
  if (chatDeleteBar) chatDeleteBar.hidden = selected.length === 0;
}

function toggleMessageSelect(message) {
  if (!chatShell || !message?.dataset.messageId) return;
  message.classList.toggle("selected");
  syncChatSelection();
}

function clearChatSelection() {
  document.querySelectorAll("#chat-messages .message.selected").forEach((msg) => msg.classList.remove("selected"));
  syncChatSelection();
}

async function deleteSelectedMessages() {
  const messages = getSelectedMessages();
  const ids = messages.map((msg) => msg.dataset.messageId).filter(Boolean);
  if (!ids.length) return;

  // Darhol ekrandan olib tashlash
  messages.forEach((msg) => msg.remove());
  clearChatSelection();
  const box = document.getElementById("chat-messages");
  if (box && !box.querySelector(".message")) {
    box.innerHTML =
      '<div class="chat-empty"><strong>Chat hali bo\'sh</strong><span>Birinchi xabarni yozib, suhbatni boshlang.</span></div>';
  }

  const body = new URLSearchParams();
  ids.forEach((id) => body.append("message_ids", id));

  try {
    const response = await fetch("/admin/chat/delete", {
      method: "POST",
      headers: {
        Accept: "application/json",
        "X-Requested-With": "fetch",
      },
      body,
      credentials: "same-origin",
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok || !result.ok) {
      // Serverga yozilmadi — sahifani yangilab holatni qayta yuklash
      window.location.href = "/?panel=chat";
    }
  } catch {
    window.location.href = "/?panel=chat";
  }
}

if (chatShell) {
  let pressTimer = null;
  let longPressTriggered = false;

  chatShell.querySelectorAll(".message[data-message-id]").forEach((message) => {
    message.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      toggleMessageSelect(message);
    });

    message.addEventListener(
      "touchstart",
      (event) => {
        if (event.touches.length !== 1) return;
        longPressTriggered = false;
        pressTimer = window.setTimeout(() => {
          longPressTriggered = true;
          toggleMessageSelect(message);
          if (navigator.vibrate) navigator.vibrate(18);
        }, 480);
      },
      { passive: true }
    );

    const cancelPress = () => {
      if (pressTimer) {
        window.clearTimeout(pressTimer);
        pressTimer = null;
      }
    };

    message.addEventListener("touchend", (event) => {
      cancelPress();
      if (longPressTriggered) {
        event.preventDefault();
        return;
      }
      if (chatShell.classList.contains("selecting")) {
        event.preventDefault();
        toggleMessageSelect(message);
      }
    });

    message.addEventListener("touchmove", cancelPress, { passive: true });
    message.addEventListener("touchcancel", cancelPress);

    message.addEventListener("click", (event) => {
      if (!chatShell.classList.contains("selecting")) return;
      event.preventDefault();
      toggleMessageSelect(message);
    });
  });
}

if (chatCancelSelect) {
  chatCancelSelect.addEventListener("click", clearChatSelection);
}

if (chatDeleteBtn) {
  chatDeleteBtn.addEventListener("click", deleteSelectedMessages);
}

syncChatSelection();
scrollChatToBottom();
