/*
 * The deck: reveal.js setup, the navigation bar, video playback and missing videos.
 *
 * Plain script, no build step: index.html loads reveal.js and its plugins first,
 * which define the globals Reveal, RevealNotes and RevealHighlight.
 */
(function () {
  "use strict";

  var RECORD_COMMAND = "uv run farm record --run reference --milestones --grid";

  // The speaker view shows the deck in preview frames, loaded with "?receiver".
  // They get no bar and play no video: the presenter's window does both.
  var isPreview = /receiver/i.test(window.location.search);
  if (isPreview) {
    document.documentElement.classList.add("speaker-preview");
  }

  var bar = document.querySelector(".deck-bar");
  var previous = bar.querySelector(".deck-prev");
  var next = bar.querySelector(".deck-next");
  var picker = bar.querySelector(".deck-picker");
  var position = bar.querySelector(".deck-position");

  // ---- Navigation bar ------------------------------------------------------

  function slideTitle(slide) {
    var heading = slide.querySelector("h1, h2");
    return heading ? heading.textContent.trim() : "";
  }

  function buildPicker() {
    Reveal.getHorizontalSlides().forEach(function (slide, index) {
      var option = document.createElement("option");
      option.value = String(index);
      option.textContent = index + 1 + " · " + slideTitle(slide);
      picker.appendChild(option);
    });
  }

  function updateBar() {
    var index = Reveal.getIndices().h;
    var total = Reveal.getTotalSlides();
    picker.value = String(index);
    position.textContent = index + 1 + " / " + total;
    previous.disabled = index === 0;
    next.disabled = index === total - 1;
  }

  // A control keeps the keyboard focus after a click; while it has it, the
  // keys act on that control, so each control lets go of focus after use.
  previous.addEventListener("click", function () {
    Reveal.prev();
    previous.blur();
  });
  next.addEventListener("click", function () {
    Reveal.next();
    next.blur();
  });
  picker.addEventListener("change", function () {
    Reveal.slide(Number(picker.value));
    picker.blur();
  });

  function toggleFullScreen() {
    if (document.fullscreenElement) {
      document.exitFullscreen();
    } else {
      document.documentElement.requestFullscreen();
    }
  }

  // ---- Videos --------------------------------------------------------------

  function showMissing(video) {
    var box = document.createElement("div");
    box.className = "missing-video";

    var what = document.createElement("p");
    what.append("Missing video ");
    var file = document.createElement("code");
    file.textContent = "presentation/" + video.getAttribute("src");
    what.append(file);

    var how = document.createElement("p");
    how.textContent = "Record it from the repository's root with";
    var command = document.createElement("code");
    command.className = "command";
    command.textContent = RECORD_COMMAND;

    box.append(what, how, command);
    video.replaceWith(box);
  }

  function watchForMissing(video) {
    // A failed load sets video.error and fires "error" in the same task, so
    // checking now and listening from now on catches it either way.
    if (video.error) {
      showMissing(video);
    } else {
      video.addEventListener("error", function () {
        showMissing(video);
      });
    }
  }

  function playCurrentSlide() {
    var current = Reveal.getCurrentSlide();
    document.querySelectorAll(".reveal video").forEach(function (video) {
      video.pause();
    });
    if (isPreview) {
      return;
    }
    current.querySelectorAll("video").forEach(function (video) {
      video.muted = true;
      video.currentTime = 0;
      var playing = video.play();
      if (playing) {
        playing.catch(function () {});
      }
    });
  }

  document.querySelectorAll(".reveal video").forEach(watchForMissing);

  // ---- reveal.js -----------------------------------------------------------

  Reveal.on("ready", function () {
    buildPicker();
    updateBar();
    playCurrentSlide();
  });
  Reveal.on("slidechanged", function () {
    updateBar();
    playCurrentSlide();
  });

  Reveal.initialize({
    width: 1920,
    height: 1080,
    margin: 0.04,
    embedded: true,
    controls: false,
    progress: false,
    slideNumber: false,
    hash: true,
    transition: "fade",
    center: false,
    // Keys go to the bar's control that has focus, not to the deck.
    keyboardCondition: function (event) {
      return !bar.contains(event.target);
    },
    // F makes the whole page full screen, bar included (embedded mode would
    // otherwise make only the slides full screen).
    keyboard: { 70: toggleFullScreen },
    plugins: [RevealNotes, RevealHighlight],
  });
})();
