(function () {
  const API = "http://192.168.0.2:9101";
  function card(name) {
    let found = null;
    document.querySelectorAll(".service-name").forEach(function (el) {
      const t = Array.from(el.childNodes).filter(function (n) { return n.nodeType === 3; })
        .map(function (n) { return n.nodeValue; }).join("").trim();
      if (!found && t === name) found = el.closest("li") || el.closest(".service-card");
    });
    return found;
  }
  function knop(c, cls, href, html, title, vraag, right) {
    const a = document.createElement("a");
    a.className = "bk-btn " + cls; a.href = href; a.title = title; a.innerHTML = html;
    if (right !== undefined) a.style.right = right;
    a.addEventListener("click", function (e) { if (!confirm(vraag)) e.preventDefault(); });
    c.appendChild(a);
  }
  function addButtons() {
    const b = card("Back-up");
    if (b && !b.querySelector(".bk-backup")) {
      b.style.position = "relative";
      knop(b, "bk-backup", API + "/backup", "&#x21BB; Nu back-up", "Nu een back-up maken",
        "Nu een back-up maken van alle containers en naar OneDrive sturen?");
    }
    const px = card("Proxmox");
    if (px && !px.querySelector(".bk-upd")) {
      px.style.position = "relative";
      knop(px, "bk-upd", API + "/updates", "&#x2B06; Updates", "Nu alle updates installeren",
        "Nu de server en alle containers bijwerken? Dit duurt 5 tot 15 minuten. Je krijgt een melding als het klaar is.", "40px");
    }
    const mc = card("Minecraft");
    if (mc && !mc.querySelector(".bk-mc")) {
      mc.style.position = "relative";
      knop(mc, "bk-mc bk-onder", API + "/minecraft?set=uit", "&#x23FB; Uit", "Minecraft-server uitzetten",
        "Minecraft-server uitzetten? Spelers die nog online zijn, worden eruit gegooid (de wereld wordt eerst bewaard).");
      knop(mc, "bk-mc bk-onder", API + "/minecraft?set=aan", "&#x25B6; Aan", "Minecraft-server aanzetten",
        "Minecraft-server aanzetten? Na ongeveer een minuut kan je verbinden.", "62px");
      const u = document.createElement("a");
      u.className = "bk-btn bk-onder bk-uitleg"; u.href = API + "/minecraft-uitleg"; u.target = "_blank";
      u.title = "Hoe join je als pc- of consolespeler?"; u.innerHTML = "&#x2753; Hoe join je?";
      u.style.right = "118px"; mc.appendChild(u);
    }
    const s = card("Beveiligingsscan");
    if (s && !s.querySelector(".bk-aan")) {
      s.style.position = "relative";
      knop(s, "bk-uit bk-onder", API + "/scanner?set=uit", "&#x23FB; Uit", "Scanner uitzetten",
        "Scanner uitzetten? (Hij gaat maandagmiddag vanzelf weer aan voor de wekelijkse scan.)");
      knop(s, "bk-aan bk-onder", API + "/scanner?set=aan", "&#x25B6; Aan", "Scanner aanzetten",
        "Scanner aanzetten om rapporten te bekijken? Na ongeveer 2 minuten is scan.thuis bereikbaar.", "62px");
    }
  }
  new MutationObserver(addButtons).observe(document.documentElement, { childList: true, subtree: true });
  addButtons();
})();
