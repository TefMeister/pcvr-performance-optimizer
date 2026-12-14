// Optimizer.cs -- PCVR Performance Optimizer's window: pick a game, pick the AI, Start; then a plain line of where the run is; at the
// end, the result. It never drives the game: Start hands the job to the AI (runner\run.py), Stop and Undo call the
// Python side. Still (no animation, no scan lines: it may hang in the headset through Window View), wide rather than tall.
//
//   TheOptimizer.exe                    the window
//   TheOptimizer.exe --test-dir <dir>   the window, with everything kept in <dir>\optimizer, and its state written to
//                                       <dir>\window-state.json after every refresh (for tests\app_test.ps1)
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Text;
using System.Threading;
using System.Windows.Forms;

static class Program {
    public const string Version = "0.1.26";
    public static string TestDir;

    [STAThread]
    static int Main(string[] args) {
        for (int i = 0; i < args.Length; i++)
            if (args[i] == "--test-dir" && i + 1 < args.Length) TestDir = args[++i];
        if (TestDir != null) Environment.SetEnvironmentVariable("OPTIMIZER_DIR", Path.Combine(TestDir, "optimizer"));
        Py.Root = Py.FindRoot(AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\'));
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new OptimizerUi());
        return 0;
    }

    public static string BaseDir() {
        string env = Environment.GetEnvironmentVariable("OPTIMIZER_DIR");
        if (!string.IsNullOrEmpty(env)) return env;
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "TheOptimizer");
    }
}

class OptimizerUi : Form {
    [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
    static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, string l);
    static readonly Color Back = Color.FromArgb(14, 15, 21), Text1 = Color.FromArgb(232, 236, 246),
                          Text2 = Color.FromArgb(150, 160, 190), Accent = Color.FromArgb(56, 196, 232);
    static readonly string[] Active = { "starting", "visiting", "cost", "tuning", "final", "applying" };

    readonly SkinLabel title = new SkinLabel(), where = new SkinLabel(), last = new SkinLabel(), status = new SkinLabel(),
                       rules = new SkinLabel();
    readonly ToolTip tip = new ToolTip();
    readonly List<string> ruleLines = new List<string>();
    readonly ComboBox games = new ComboBox(), agents = new ComboBox(), target = new ComboBox();
    // 0.1.5 (Tefa 2026-12-12: "there has to be option for the refresh rate up to 144"): the headset's refresh rate the
    // tour holds. The same list as the Python side's TARGETS_HZ (engine/settings.py); the runner refuses any other.
    static readonly int[] AllTargets = { 72, 80, 90, 100, 120, 144 };
    static bool Standalone { get { return File.Exists(Path.Combine(Py.Root, "standalone.txt")); } }
    readonly List<bool> packNoAi = new List<bool>();
    readonly List<string> packNeedsAi = new List<string>();
    bool NoAi() { return Standalone || agents.SelectedIndex == 1; }
    int[] Targets = AllTargets;
    // 0.1.13 (OPT-037, Tefa: "can the app also detect the connected headset and also there be a choice of a
    // button/dropdown list to select different headsets"): the headset a run is tuned for; the found one first.
    readonly ComboBox headsetPick = new ComboBox();
    readonly SkinLabel found = new SkinLabel();
    readonly List<string> headsetIds = new List<string>();
    readonly List<int[]> headsetRates = new List<int[]>();
    readonly SkinButton start = new SkinButton(), stop = new SkinButton(), undo = new SkinButton(), learn = new SkinButton(),
                        share = new SkinButton();
    readonly TextBox learnName = new TextBox();
    // 0.1.21 (OPT-070, Tefa 2026-12-12: "only user at the controls ... optimizer must stay on top all the time, user then
    // follows instructions ... press button "DONE" ... press "CLOSED" and so on"): the guided run's step buttons; their
    // words come from the step (guide.json); a press is written to guide-answer.json for the runner to check.
    readonly SkinButton guide1 = new SkinButton(), guide2 = new SkinButton(), startGame = new SkinButton();
    // 0.1.23 (OPT-073, Tefa 2026-12-12: "a button that says frozen/crashed, so it knows that the data is void and has to
    // be measured again from the start of the game"): shown at every guided step; two presses (no pop-up over the game)
    readonly SkinButton frozenBtn = new SkinButton();
    // 0.1.23 (OPT-071, Tefa 2026-12-12: "must either locate installed games automatically or optionally have a button
    // guide the app to the install folder"): Steam, GOG and Epic are searched by themselves; this button takes a folder
    readonly SkinButton findGame = new SkinButton();
    readonly List<string[]> allPacks = new List<string[]>();     // name, label, installed ("1"/"0"), program name
    DateTime frozenArmed = DateTime.MinValue;
    const string FrozenText = "Frozen / crashed", FrozenSure = "Sure? Press again";
    string guideId = null;
    readonly List<string> guideButtons = new List<string>();
    const string NoAiChoice = "No AI (you at the controls)", RunChoice = "You at the controls (no AI)";
    static readonly Font WhereFont = new Font("Segoe UI Semibold", 12.5f), GuideFont = new Font("Segoe UI Semibold", 16f);
    readonly SkinCheckBox headset = new SkinCheckBox();
    readonly TextBox result = new TextBox();
    readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
    readonly List<string> names = new List<string>();
    string lastAction = "", busy = null;
    int learnTicks = -1;
    bool noGame = false;          // while a learn run goes: the game list is read again every 20 s, so its draft shows

    public OptimizerUi() {
        Text = "PCVR Performance Optimizer " + Program.Version;
        BackColor = Back; ForeColor = Text1;
        Font = new Font("Segoe UI", 10f);
        ClientSize = new Size(1120, 476);
        MinimumSize = new Size(900, 360);
        string ico = FirstFile(Path.Combine(Py.Root, "optimizer.ico"), Path.Combine(Py.Root, "app", "optimizer.ico"));
        if (ico != null) { Icon = new Icon(ico); Backdrop.Init(this, ico, Back); }

        title.Text = "PCVR Performance Optimizer " + Program.Version;
        title.Font = new Font("Segoe UI Semibold", 17f);
        title.ForeColor = Text1; title.AutoSize = true; title.Location = new Point(18, 12);

        Place(new SkinLabel { Text = "Game", ForeColor = Text2, AutoSize = true }, 20, 66);
        games.DropDownStyle = ComboBoxStyle.DropDownList; games.Bounds = new Rectangle(70, 62, 238, 28);
        findGame.Text = "Find game..."; findGame.FlatStyle = FlatStyle.Flat; findGame.ForeColor = Color.White;
        findGame.BackColor = Color.FromArgb(52, 58, 80); findGame.Tag = findGame.BackColor; findGame.Font = new Font("Segoe UI", 9.5f);
        findGame.FlatAppearance.BorderColor = Color.FromArgb(78, 84, 106); findGame.Bounds = new Rectangle(314, 61, 88, 30);
        findGame.Click += (s, e) => FindGameMenu();
        tip.SetToolTip(findGame, "A game installed somewhere it was not found (another drive, GOG, Epic, a copy of its own): show the app its folder");
        Controls.Add(findGame);
        Place(new SkinLabel { Text = "AI", ForeColor = Text2, AutoSize = true }, 418, 66);
        agents.DropDownStyle = ComboBoxStyle.DropDownList; agents.Bounds = new Rectangle(444, 62, 250, 28);
        // 0.1.18 (OPT-050, Tefa: "there must be an option to download both AI assisted and standalone versions of the
        // app"): "No AI" runs runner\standalone.py; the standalone download (a standalone.txt beside the app) has only it.
        if (Standalone) { agents.Items.Add(NoAiChoice); agents.Visible = false; }     // F-398: a fixed line instead
        else agents.Items.AddRange(new object[] { "Claude Code", NoAiChoice, "other MCP agents (untested)" });
        agents.SelectedIndex = 0;
        foreach (var c in new[] { games, agents }) { c.BackColor = Color.FromArgb(24, 26, 34); c.ForeColor = Text1; c.FlatStyle = FlatStyle.Flat; }

        Button(start, "Start", 712, Color.FromArgb(40, 120, 90));
        Button(stop, "Stop", 812, Color.FromArgb(140, 52, 52));
        Button(undo, "Undo", 912, Color.FromArgb(52, 58, 80));
        // 0.1.17 (OPT-031, Tefa: "help improve the optimizer by sharing the logs with the developer"): opt-in; shows the
        // exact report first, then opens a ready-filled GitHub issue the person sends themselves.
        Button(share, "Share...", 1012, Color.FromArgb(40, 90, 130));
        // 0.1.3 (Workshop stranger test 2026-12-12): the box said "for the final lap", but a ticked run uses the real
        // headset for the WHOLE run (runner --headset); the words now say what it does.
        headset.Text = "I'll wear the headset (the whole run)"; headset.ForeColor = Text2; headset.AutoSize = true;
        headset.Location = new Point(70, 98);
        Place(new SkinLabel { Text = "Target", ForeColor = Text2, AutoSize = true }, 418, 101);
        target.DropDownStyle = ComboBoxStyle.DropDownList; target.Bounds = new Rectangle(476, 97, 218, 28);
        foreach (int hz in Targets) target.Items.Add(hz + " frames a second (" + hz + " Hz)");
        target.SelectedIndex = 0;
        target.BackColor = Color.FromArgb(24, 26, 34); target.ForeColor = Text1; target.FlatStyle = FlatStyle.Flat;
        Place(new SkinLabel { Text = "Headset", ForeColor = Text2, AutoSize = true }, 20, 134);
        headsetPick.DropDownStyle = ComboBoxStyle.DropDownList; headsetPick.Bounds = new Rectangle(90, 130, 310, 28);
        headsetPick.BackColor = Color.FromArgb(24, 26, 34); headsetPick.ForeColor = Text1; headsetPick.FlatStyle = FlatStyle.Flat;
        found.ForeColor = Text2; found.AutoSize = false; found.AutoEllipsis = true; found.Bounds = new Rectangle(418, 134, 682, 22);
        found.Anchor = AnchorStyles.Left | AnchorStyles.Right | AnchorStyles.Top;
        // 0.1.8 (OPT-007, "learn this game"): a new game's name, and Learn: the AI drafts its pack from the game's notes
        // and folders, every guess marked; the draft shows in the Game list as a draft.
        learnName.Bounds = new Rectangle(712, 98, 188, 26); learnName.BackColor = Color.FromArgb(24, 26, 34);
        learnName.ForeColor = Text1; learnName.BorderStyle = BorderStyle.FixedSingle;
        Button(learn, "Learn", 912, Color.FromArgb(70, 60, 120)); learn.Top = 96;
        // 0.1.14 (F-390): a grey hint inside the box (EM_SETCUEBANNER) and tips on both
        HandleCreated += (s, e) => SendMessage(learnName.Handle, 0x1501, (IntPtr)1, "a game with no pack: its name");
        tip.SetToolTip(learnName, "A game PCVR Performance Optimizer has no pack for: type its name, then press Learn");
        tip.SetToolTip(learn, "Make a pack for a game that has none: an AI reads its notes and folders (uses your AI account)");

        where.Font = new Font("Segoe UI Semibold", 12.5f); where.ForeColor = Accent; where.AutoSize = true;
        // 0.1.11 (OPT-010): the picked game's rules, the floors the tour never goes under, on one line (all of them in
        // the tip); wide rather than tall.
        rules.ForeColor = Color.FromArgb(214, 190, 120); rules.AutoSize = false; rules.Bounds = new Rectangle(20, 166, 1080, 22);
        rules.Anchor = AnchorStyles.Left | AnchorStyles.Right | AnchorStyles.Top; rules.AutoEllipsis = true;
        where.Location = new Point(20, 192);
        last.ForeColor = Text2; last.AutoSize = true; last.Location = new Point(20, 222);
        result.Multiline = true; result.ReadOnly = true; result.ScrollBars = ScrollBars.Vertical;
        result.BackColor = Color.FromArgb(20, 22, 30); result.ForeColor = Text1; result.BorderStyle = BorderStyle.FixedSingle;
        result.Font = new Font("Consolas", 9.5f);
        result.Bounds = new Rectangle(20, 252, 1080, 186);
        result.Anchor = AnchorStyles.Left | AnchorStyles.Right | AnchorStyles.Top | AnchorStyles.Bottom;
        // 0.1.14 (F-391, stranger test): the line ends in "..." where the window does, the whole of it in its tip
        status.ForeColor = Text2; status.AutoSize = false; status.AutoEllipsis = true; status.Bounds = new Rectangle(20, 446, 1080, 22);
        status.Anchor = AnchorStyles.Left | AnchorStyles.Bottom;
        Controls.AddRange(new Control[] { title, games, agents, target, headsetPick, found, learnName, learn, start, stop, undo, share, headset, rules, where, last, result, status });

        start.Click += (s, e) => StartRun();
        stop.Click += (s, e) => Background("stopping (the game closes by its own quit, the saves go back) ...", "--stop");
        undo.Click += (s, e) => Background("putting every file back ...", "--undo");
        learn.Click += (s, e) => StartLearn();
        agents.SelectedIndexChanged += (s, e) => RefreshNow();
        if (Standalone) {
            learn.Visible = false; learnName.Visible = false;
            Place(new SkinLabel { Text = RunChoice, ForeColor = Text2, AutoSize = true }, 444, 66);
        }
        share.Click += (s, e) => ShareTour();
        foreach (var g in new[] { guide1, guide2 }) {
            g.FlatStyle = FlatStyle.Flat; g.ForeColor = Color.White; g.Visible = false; g.Font = new Font("Segoe UI Semibold", 11f);
            g.FlatAppearance.BorderColor = Color.FromArgb(78, 84, 106);
            g.Anchor = AnchorStyles.Right | AnchorStyles.Top;
            var me = g;
            g.Click += (s, e) => GuidePress(me.Text);
        }
        guide1.Bounds = new Rectangle(770, 196, 150, 36); guide1.BackColor = Color.FromArgb(40, 120, 90); guide1.Tag = guide1.BackColor;
        guide2.Bounds = new Rectangle(930, 196, 170, 36); guide2.BackColor = Color.FromArgb(70, 74, 96); guide2.Tag = guide2.BackColor;
        Controls.Add(guide1); Controls.Add(guide2);
        // the design's one launch helper: on a "Start the game" step, the person may press this instead of starting the
        // game themselves; it names the pretend headset for that start only (no robot: nothing else is done)
        startGame.Text = "Start the game (pretend headset)"; startGame.FlatStyle = FlatStyle.Flat; startGame.ForeColor = Color.White;
        startGame.BackColor = Color.FromArgb(52, 58, 80); startGame.Tag = startGame.BackColor; startGame.Visible = false;
        startGame.FlatAppearance.BorderColor = Color.FromArgb(78, 84, 106); startGame.Anchor = AnchorStyles.Right | AnchorStyles.Top;
        startGame.Bounds = new Rectangle(770, 236, 214, 30);
        startGame.Click += (s, e) => {
            string game = Game(); if (game == null) return;
            Py.Start("runner\\guided.py " + Py.Quote(game) + " --start-game" + (HeadsetId() != null ? " --headset-profile " + HeadsetId() : ""));
            SetStatus("starting the game on the pretend headset ...");
        };
        Controls.Add(startGame);
        frozenBtn.Text = FrozenText; frozenBtn.FlatStyle = FlatStyle.Flat; frozenBtn.ForeColor = Color.White;
        frozenBtn.BackColor = Color.FromArgb(120, 44, 44); frozenBtn.Tag = frozenBtn.BackColor; frozenBtn.Visible = false;
        frozenBtn.FlatAppearance.BorderColor = Color.FromArgb(78, 84, 106); frozenBtn.Anchor = AnchorStyles.Right | AnchorStyles.Top;
        frozenBtn.Font = new Font("Segoe UI", 9.5f);
        frozenBtn.Bounds = new Rectangle(990, 236, 110, 30);
        frozenBtn.Click += (s, e) => FrozenPress();
        tip.SetToolTip(frozenBtn, "The game froze or crashed: this run's readings are thrown away and it starts over from the first game start (press twice)");
        Controls.Add(frozenBtn);
        tip.SetToolTip(share, "Help improve PCVR Performance Optimizer: send this tour's result to the developer (you see it all first)");
        games.SelectedIndexChanged += (s, e) => { ShowLastTarget(); RefreshNow(); };
        timer.Interval = 1000;
        timer.Tick += (s, e) => {
            if (learnTicks >= 0 && ++learnTicks % 20 == 0 && busy == null) {
                string keep = Game(); LoadGames();
                int i = keep == null ? -1 : names.IndexOf(keep); if (i >= 0) games.SelectedIndex = i;
            }
            RefreshNow();
        };
        headsetPick.SelectedIndexChanged += (s, e) => FillTargets();
        Shown += (s, e) => { LoadHeadsets(); LoadGames(); timer.Start(); };
    }

    static string FirstFile(params string[] paths) {
        foreach (var p in paths) if (File.Exists(p)) return p;
        return null;
    }

    void Place(Control c, int x, int y) { c.Location = new Point(x, y); Controls.Add(c); }

    void Button(SkinButton b, string text, int x, Color face) {
        b.Text = text; b.Bounds = new Rectangle(x, 60, 88, 32);
        b.FlatStyle = FlatStyle.Flat; b.BackColor = face; b.ForeColor = Color.White; b.Tag = face;
        b.FlatAppearance.BorderColor = Color.FromArgb(78, 84, 106);
    }

    int TargetHz() { return Targets[Math.Max(0, Math.Min(target.SelectedIndex, Targets.Length - 1))]; }

    string HeadsetId() { int i = headsetPick.SelectedIndex; return i >= 0 && i < headsetIds.Count ? headsetIds[i] : null; }

    void LoadHeadsets() {
        int code;
        string text = Py.Run("-m engine.cli headsets --json", out code, 30000);
        var d = code == 0 ? Json.Obj(Json.Parse(text.Trim())) : null;
        headsetIds.Clear(); headsetRates.Clear(); headsetPick.Items.Clear();
        headsetIds.Add(null); headsetRates.Add(AllTargets); headsetPick.Items.Add("no particular headset");
        var rows = d == null ? null : Json.Arr(Get(d, "headsets"));
        var f = d == null ? null : Json.Obj(Get(d, "found"));
        string fid = f == null ? "" : Json.Str(Get(f, "id"));
        int pick = 0;
        if (rows != null) foreach (var r in rows) {
            var o = Json.Obj(r); if (o == null) continue;
            var rl = new List<int>(); var ra = Json.Arr(Get(o, "rates"));
            if (ra != null) foreach (var x in ra) rl.Add((int)Json.Num(x, 0));
            headsetIds.Add(Json.Str(Get(o, "id"))); headsetRates.Add(rl.ToArray());
            bool here = Json.Str(Get(o, "id")) == fid;
            headsetPick.Items.Add(Json.Str(Get(o, "label")) + (here ? "  (found on this PC)" : ""));
            if (here) pick = headsetIds.Count - 1;
        }
        headsetPick.SelectedIndex = pick;
        found.Text = f == null ? "" : (fid.Length > 0 ? "Found: " + Json.Str(Get(f, "how")) : Json.Str(Get(f, "how")));
        tip.SetToolTip(found, found.Text);
        FillTargets();
    }

    // the Target list holds only the picked headset's rates; the pick is kept when the new list has it
    void FillTargets() {
        int keep = target.Items.Count > 0 ? TargetHz() : 72;
        int i = headsetPick.SelectedIndex;
        Targets = i >= 0 && i < headsetRates.Count && headsetRates[i].Length > 0 ? headsetRates[i] : AllTargets;
        target.Items.Clear();
        foreach (int hz in Targets) target.Items.Add(hz + " frames a second (" + hz + " Hz)");
        int at = Array.IndexOf(Targets, keep);
        target.SelectedIndex = at >= 0 ? at : 0;
    }

    // the target picked last time for this game (runner --last-target), so a second run asks nothing again
    void ShowLastTarget() {
        string game = Game();
        if (game == null) return;
        int code;
        string said = Py.Run("runner\\run.py " + Py.Quote(game) + " --last-target", out code, 20000).Trim();
        int hz;
        if (code == 0 && int.TryParse(said, out hz)) { int i = Array.IndexOf(Targets, hz); if (i >= 0) target.SelectedIndex = i; }
    }

    string Game() { return games.SelectedIndex >= 0 && games.SelectedIndex < names.Count ? names[games.SelectedIndex] : null; }

    void LoadGames() {
        int code;
        string text = Py.Run("-m engine.cli packs --json", out code, 60000);
        names.Clear(); games.Items.Clear(); ruleLines.Clear(); packNoAi.Clear(); packNeedsAi.Clear(); allPacks.Clear();
        var rows = Json.Arr(code == 0 ? Json.Parse(text.Trim()) : null);
        if (rows == null) { SetStatus("the game list could not be read: " + text.Trim()); RefreshNow(); return; }
        var notHere = new List<string>();   // 0.1.3: packs whose game is not on this PC, named in the status line
        foreach (var r in rows) {
            var o = Json.Obj(r);
            if (o != null) allPacks.Add(new[] { Json.Str(o["name"]), Json.Str(o["label"]), Json.Bool(o["installed"]) ? "1" : "0", Json.Str(Get(o, "exe_name")) });
            // 0.1.4: the short name (before " (") keeps the line inside the 170 characters the status line shows
            if (o != null && !Json.Bool(o["installed"])) { string l = Json.Str(o["label"]); int cut = l.IndexOf(" ("); notHere.Add(cut > 0 ? l.Substring(0, cut) : l); }
            if (o == null || !Json.Bool(o["installed"])) continue;
            names.Add(Json.Str(o["name"]));
            packNoAi.Add(Json.Bool(Get(o, "standalone")));
            var na = Json.Arr(Get(o, "needs_ai"));
            packNeedsAi.Add(na != null && na.Count > 0 ? Json.Str(na[0]) : "");
            var rl = Json.Arr(Get(o, "rules"));
            var parts = new List<string>();
            if (rl != null) foreach (var x in rl) parts.Add(Json.Str(x));
            ruleLines.Add(string.Join("  ·  ", parts.ToArray()));
            double guesses = Json.Num(Get(o, "unchecked"), 0);
            string tag = Json.Bool(Get(o, "draft")) ? "  (draft: " + guesses + " lines to check)"
                       : Json.Bool(o["complete"]) ? "" : "  (its pack is incomplete)";
            if (Standalone && !Json.Bool(Get(o, "standalone"))) tag += "  (needs the AI version)";
            games.Items.Add(Json.Str(o["label"]) + tag);
        }
        // a run left going (or cut off) is shown first: that is the game the person came back for
        int pick = 0;
        for (int i = 0; i < names.Count; i++) if (IsActive(ReadProgress(names[i]))) { pick = i; break; }
        if (names.Count > 0) games.SelectedIndex = pick;
        // 0.1.3 (Workshop stranger test 2026-12-12): with the Silent Hill 2 pack shipped but the game not installed, the
        // old line said "no game here has a pack yet": the game was missing, not the pack.
        else if (notHere.Count > 0)
            // 0.1.14 (F-391): plural with several packs; the reason also beside Start (the line above the result)
            SetStatus(string.Join(", ", notHere.ToArray()) + (notHere.Count > 1 ? " have packs, but their games or VR mods are"
                      : " has a pack, but the game or its VR mod is") + " not found on this PC: press Find game... to show where it is");
        else SetStatus("no game here has a pack yet: a game pack says how to launch, quit and tune a game");
        games.Enabled = names.Count > 0;      // an empty list is greyed, not drawn as if something were picked
        noGame = names.Count == 0;
        RefreshNow();
    }

    static Dictionary<string, object> ReadProgress(string game) {
        try { return Json.Obj(Json.Parse(File.ReadAllText(Path.Combine(Program.BaseDir(), game, "progress.json")))); }
        catch (Exception) { return null; }
    }

    static bool IsActive(Dictionary<string, object> p) {
        return p != null && Array.IndexOf(Active, Json.Str(Get(p, "phase"))) >= 0;
    }

    static object Get(Dictionary<string, object> d, string k) { object v; return d != null && d.TryGetValue(k, out v) ? v : null; }

    static int AgentPid(string game) {
        try {
            var r = Json.Obj(Json.Parse(File.ReadAllText(Path.Combine(Program.BaseDir(), game, "agent", "run.json"))));
            return (int)Json.Num(Get(r, "pid"), -1);
        } catch (Exception) { return -1; }
    }

    void ShowRules() {
        int i = games.SelectedIndex;
        string r = i >= 0 && i < ruleLines.Count ? ruleLines[i] : "";
        string shown = r.Length == 0 ? "" : "Rules for this game (the tour never goes past them): " + r;
        if (rules.Text != shown) { rules.Text = shown; tip.SetToolTip(rules, shown.Replace("  ·  ", "\n")); }
    }

    // ---- guided mode (OPT-070) ---------------------------------------------------------------------------------------
    static Dictionary<string, object> ReadGuide(string game) {
        try { return Json.Obj(Json.Parse(File.ReadAllText(Path.Combine(Program.BaseDir(), game, "guide.json")))); }
        catch (Exception) { return null; }
    }

    void GuidePress(string button) {
        string game = Game();
        if (game == null || guideId == null) return;
        string path = Path.Combine(Program.BaseDir(), game, "guide-answer.json"), tmp = path + ".tmp";
        try {
            File.WriteAllText(tmp, "{\"id\":" + Json.Write(guideId) + ",\"button\":" + Json.Write(button) + "}");
            if (File.Exists(path)) File.Delete(path);
            File.Move(tmp, path);
            SetStatus("pressed " + button + ": checking ...");
        } catch (IOException) { }
    }

    // Find game...: the games with a pack (a found one can be pointed elsewhere too), then its folder
    void FindGameMenu() {
        var menu = new ContextMenuStrip();
        foreach (var p in allPacks) {
            var me = p;
            string label = p[1]; int cut = label.IndexOf(" ("); if (cut > 0) label = label.Substring(0, cut);
            menu.Items.Add(label + (p[2] == "1" ? "   (found)" : "   (not found)"), null, (s, e) => PickGameFolder(me));
        }
        if (menu.Items.Count == 0) { SetStatus("no game pack to find a game for"); return; }
        menu.Show(findGame, new Point(0, findGame.Height));
    }

    void PickGameFolder(string[] p) {
        string label = p[1]; int cut = label.IndexOf(" ("); if (cut > 0) label = label.Substring(0, cut);
        using (var dlg = new FolderBrowserDialog()) {
            dlg.Description = "Where is " + label + " installed? Pick its folder (the one with " + p[3] + " in it, or the folder above it).";
            dlg.ShowNewFolderButton = false;
            if (dlg.ShowDialog(this) != DialogResult.OK) return;
            int code;
            string text = Py.Run("-m engine.cli gamefolder " + Py.Quote(p[0]) + " " + Py.Quote(dlg.SelectedPath) + " --json", out code, 60000);
            var o = Json.Obj(Json.Parse(text.Trim()));
            SetStatus(o != null ? Json.Str(Get(o, "said")) : text.Trim());
            if (o != null && Json.Bool(Get(o, "ok"))) {
                LoadGames();
                int i = names.IndexOf(p[0]); if (i >= 0) games.SelectedIndex = i;
            }
        }
    }

    // the first press arms it for a few seconds, the second writes guide-frozen.json for the runner (engine/guide.py)
    void FrozenPress() {
        string game = Game();
        if (game == null || guideId == null) return;
        if ((DateTime.Now - frozenArmed).TotalSeconds > 6) {
            frozenArmed = DateTime.Now; frozenBtn.Text = FrozenSure;
            SetStatus("press it again to throw this run's readings away and start over from the first game start");
            return;
        }
        frozenArmed = DateTime.MinValue; frozenBtn.Text = FrozenText;
        string path = Path.Combine(Program.BaseDir(), game, "guide-frozen.json"), tmp = path + ".tmp";
        double now = (DateTime.UtcNow - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalSeconds;
        try {
            File.WriteAllText(tmp, "{\"at\":" + now.ToString("F3", System.Globalization.CultureInfo.InvariantCulture) + "}");
            if (File.Exists(path)) File.Delete(path);
            File.Move(tmp, path);
            SetStatus("Frozen / crashed: this run's readings are thrown away; follow the line");
        } catch (IOException) { }
    }

    // the step line wraps in the space left of the buttons (two lines at most), its why line under it, the result box
    // below both; back to the normal one-line layout when no step shows
    void GuideLayout(bool guided) {
        int bottom = result.Bottom;
        if (guided) {
            where.AutoSize = false;
            where.Bounds = new Rectangle(20, rules.Bottom + 4, guide1.Left - 32, 62);
            last.Location = new Point(20, where.Bottom + 2);
            result.Top = where.Bottom + 28;
        } else {
            where.AutoSize = true;
            where.Location = new Point(20, 192);
            last.Location = new Point(20, 222);
            result.Top = 252;
        }
        result.Height = Math.Max(60, bottom - result.Top);
    }

    // a guided step showing: its line big, its why under it, its buttons; the window on top (TopMost only: it never
    // takes the game's keyboard). Returns true when a step is shown.
    bool ShowGuide(string game, bool agentAlive) {
        var g = game != null && agentAlive ? ReadGuide(game) : null;
        guideButtons.Clear();
        if (g == null) {
            guideId = null;
            guide1.Visible = guide2.Visible = startGame.Visible = frozenBtn.Visible = false;
            if (where.Font != WhereFont) { where.Font = WhereFont; GuideLayout(false); }
            if (TopMost) TopMost = false;
            return false;
        }
        guideId = Json.Str(Get(g, "id"));
        foreach (var b in Json.Arr(Get(g, "buttons")) ?? new List<object>()) guideButtons.Add(Json.Str(b));
        if (where.Font != GuideFont) { where.Font = GuideFont; GuideLayout(true); }
        string line = Json.Str(Get(g, "line")), why = Json.Str(Get(g, "why"));
        if (where.Text != line) where.Text = line;
        if (last.Text != why) last.Text = why;
        guide1.Visible = guideButtons.Count > 0; guide2.Visible = guideButtons.Count > 1;
        if (guideButtons.Count > 0 && guide1.Text != guideButtons[0]) guide1.Text = guideButtons[0];
        if (guideButtons.Count > 1 && guide2.Text != guideButtons[1]) guide2.Text = guideButtons[1];
        startGame.Visible = line.StartsWith("Start the game") && !headset.Checked;
        frozenBtn.Visible = true;
        if (frozenBtn.Text != FrozenText && (DateTime.Now - frozenArmed).TotalSeconds > 6) frozenBtn.Text = FrozenText;
        if (!TopMost) TopMost = true;
        return true;
    }

    void RefreshNow() {
        string game = Game();
        ShowRules();
        var p = game == null ? null : ReadProgress(game);
        int pid = game == null ? -1 : AgentPid(game);
        bool agentAlive = pid > 0 && Py.Alive(pid);
        bool active = agentAlive || IsActive(p);
        string line = "", lastLine = "";
        if (p != null) {
            string phase = Json.Str(Get(p, "phase"));
            int total = (int)Json.Num(Get(p, "spots_total"), 0), done = (int)Json.Num(Get(p, "spots_done"), 0);
            string at = Json.Str(Get(p, "at_label")), doing = Json.Str(Get(p, "doing")), step = Json.Str(Get(p, "step"));
            line = PhaseWords(phase, Json.Num(Get(p, "round"), 0));
            double tgt = Json.Num(Get(p, "target"), 0);
            if (tgt > 0 && active) line += "   (holding " + tgt + " a second)";
            if (total > 0 && (phase == "visiting" || phase == "final")) line += "   spot " + Math.Min(done + 1, total) + " of " + total;
            if (at.Length > 0) line += "   " + at;
            if (step.Length > 0 && active) line += "   (" + StepWords(step) + ")";
            if (doing.Length > 0) line += "   " + doing;
            lastLine = Json.Str(Get(p, "last"));
            if (active && !agentAlive) lastLine = "No AI is running this now (it was cut off): Stop closes the game by its own quit and puts everything back.";
        } else if (game != null) line = NoAi() ? "ready: press Start, then follow the line here (you stay at the controls)"
                                                : "ready: press Start and walk away; the AI does the rest";
        else if (noGame) line = "No game to tune on this PC yet: the line at the bottom says why" + (Standalone ? "" : " (or Learn a new game's pack)");
        if (!ShowGuide(game, agentAlive)) {
            if (where.Text != line) where.Text = line;
            if (last.Text != lastLine) last.Text = lastLine.Length > 160 ? lastLine.Substring(0, 160) + " ..." : lastLine;
        }
        string res = game == null ? "" : ReadResult(game);
        if (result.Text != res) result.Text = res;
        if (game != null && !active && p != null) {
            string ph = Json.Str(Get(p, "phase"));
            if (ph == "done" || ph == "stopped") {
                // F-451: the bottom line still said "pressed DONE: checking ..." after the run had ended
                if (lastAction.StartsWith("pressed ")) SetStatus(ph == "done" ? "All done: the changes are in the little window, the whole story above" : "stopped");
                if (!endOpen) BeginInvoke((Action)(() => ShowEnd(game)));
            }
        }
        bool idle = busy == null;
        int gi = games.SelectedIndex;
        bool runnable = !NoAi() || (gi >= 0 && gi < packNoAi.Count && packNoAi[gi]);
        Enable(start, idle && game != null && !active && runnable);
        if (game != null && !active && !runnable && line.StartsWith("ready"))
            line = "this game's pack still needs the AI: " + (gi >= 0 && gi < packNeedsAi.Count ? packNeedsAi[gi] : "");
        Enable(stop, idle && game != null && active);
        Enable(undo, idle && game != null && !active);
        Enable(share, idle && game != null && !active && res.Length > 0);
        headset.Enabled = !active;
        target.Enabled = !active;
        headsetPick.Enabled = !active;
        WriteTestState(line);
    }

    // 0.1.3 (Workshop stranger test 2026-12-12): a flat button keeps its colour when off, so a greyed-out Start still
    // looked green and clickable. Off = a dull grey face and dim words; on = its own colour again (kept in Tag).
    static void Enable(Control c, bool on) {
        if (c.Enabled == on) return;
        c.Enabled = on;
        if (c.Tag is Color) {
            c.BackColor = on ? (Color)c.Tag : Color.FromArgb(44, 46, 56);
            c.ForeColor = on ? Color.White : Color.FromArgb(110, 114, 130);
        }
    }

    static string PhaseWords(string phase, double round) {
        switch (phase) {
            case "starting": return "starting";
            case "visiting": return "visiting the spots";
            case "cost": return "measuring the connector's own cost";
            case "tuning": return "tuning at the worst spot";
            case "final": return "final lap" + (round > 1 ? " (round " + round + ")" : "");
            case "applying": return "writing the settings";
            case "done": return "ALL DONE!";
            case "stopped": return "stopped";
            case "undone": return "everything put back";
            default: return phase;
        }
    }

    static string StepWords(string step) {
        switch (step) {
            case "reach": return "getting there";
            case "settle": return "letting it settle";
            case "god": return "god mode";
            case "look": return "looking around and measuring";
            default: return step;
        }
    }

    bool endOpen;

    // The end window (Tefa 2026-12-14: "a clear and simple window that pops up in the end with just the settings that
    // were changed and from what to what ... the beginning framerate and final fps, and tells the user plainly in 2
    // categories what are the biggest contributors and what are small gains"). Shown once per run (end.seen).
    void ShowEnd(string game) {
        if (endOpen) return;
        string dir = Path.Combine(Program.BaseDir(), game);
        Dictionary<string, object> e;
        try { e = Json.Obj(Json.Parse(File.ReadAllText(Path.Combine(dir, "end.json")))); } catch (Exception) { return; }
        if (e == null) return;
        string stamp = Json.Str(Get(e, "stamp")), seenFile = Path.Combine(dir, "end.seen");
        try { if (File.Exists(seenFile) && File.ReadAllText(seenFile).Trim() == stamp) return; } catch (Exception) { }
        try { File.WriteAllText(seenFile, stamp); } catch (Exception) { }
        endOpen = true;
        var sb = new StringBuilder();
        double f0 = Json.Num(Get(e, "start_fps"), -1), f1 = Json.Num(Get(e, "final_fps"), -1);
        double l0 = Json.Num(Get(e, "start_low1"), -1), l1 = Json.Num(Get(e, "final_low1"), -1);
        double tgt = Json.Num(Get(e, "target"), 0);
        sb.Append("FRAME RATE (target " + tgt + " a second)\r\n");
        sb.Append("  at the start:  " + (f0 >= 0 ? f0 + " a second" : "not measured") + (l0 >= 0 ? "   (slowest 1%: " + l0 + ")" : "") + "\r\n");
        sb.Append("  at the end:    " + (f1 >= 0 ? f1 + " a second" : "not measured") + (l1 >= 0 ? "   (slowest 1%: " + l1 + ")" : "") + "\r\n\r\n");
        var changed = Json.Arr(Get(e, "changed")) ?? new List<object>();
        sb.Append("SETTINGS CHANGED (from -> to)\r\n");
        if (changed.Count == 0) sb.Append("  none: every setting is as it was\r\n");
        foreach (var c in changed) {
            var d = Json.Obj(c);
            sb.Append("  " + Json.Str(Get(d, "label")) + ":  " + Json.Str(Get(d, "from")) + "  ->  " + Json.Str(Get(d, "to")) + "\r\n");
        }
        sb.Append("\r\nBIGGEST CONTRIBUTORS\r\n");
        var big = Json.Arr(Get(e, "big")) ?? new List<object>();
        if (big.Count == 0) sb.Append("  none\r\n");
        foreach (var b in big) sb.Append("  " + Json.Str(b) + "\r\n");
        sb.Append("\r\nSMALL GAINS\r\n");
        var small = Json.Arr(Get(e, "small")) ?? new List<object>();
        if (small.Count == 0) sb.Append("  none\r\n");
        foreach (var b in small) sb.Append("  " + Json.Str(b) + "\r\n");
        string why = Json.Str(Get(e, "why"));
        if (why.Length > 0) sb.Append("\r\nWHY IT STOPPED THERE\r\n  " + why + "\r\n");
        bool done = Json.Str(Get(e, "phase")) == "done";
        var f = new Form { Text = done ? "ALL DONE!" : "Stopped", ClientSize = new Size(760, 520), BackColor = Back, ForeColor = Text1,
                           Font = Font, StartPosition = FormStartPosition.CenterParent, MinimizeBox = false, MaximizeBox = false, TopMost = true };
        var head = new Label { Text = done ? "ALL DONE!" : "Stopped", Bounds = new Rectangle(14, 8, 730, 40),
                               Font = new Font(Font.FontFamily, 18f, FontStyle.Bold), ForeColor = Color.FromArgb(56, 196, 232) };
        var box = new TextBox { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Text = sb.ToString(),
                                Bounds = new Rectangle(14, 54, 730, 410), BackColor = Color.FromArgb(20, 22, 30), ForeColor = Text1,
                                Font = new Font("Consolas", 10f), BorderStyle = BorderStyle.FixedSingle };
        var ok = new Button { Text = "OK", Bounds = new Rectangle(14, 474, 120, 34), DialogResult = DialogResult.OK,
                              FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(40, 90, 130), ForeColor = Color.White };
        f.Controls.AddRange(new Control[] { head, box, ok });
        f.AcceptButton = ok; f.CancelButton = ok;
        if (Program.TestDir != null) { File.WriteAllText(Path.Combine(Program.TestDir, "end_window.txt"), sb.ToString()); endOpen = false; return; }
        try { f.ShowDialog(this); } finally { endOpen = false; }
    }

    static string ReadResult(string game) {
        try { return File.ReadAllText(Path.Combine(Program.BaseDir(), game, "result.txt")).Replace("\r\n", "\n").Replace("\n", "\r\n"); }
        catch (Exception) { return ""; }
    }

    void StartRun() {
        string game = Game();
        if (game == null) return;
        string opts = (headset.Checked ? " --headset" : "") + " --target " + TargetHz()
                      + (HeadsetId() != null ? " --headset-profile " + HeadsetId() : "");
        if (NoAi()) {
            Py.Start("runner\\guided.py " + Py.Quote(game) + opts);
            SetStatus("started with you at the controls (" + TargetHz() + " frames a second): follow the line at the top, this window stays on top");
            RefreshNow();
            return;
        }
        if (agents.SelectedIndex != 0) {
            SetStatus("other AI agents are untested: add its command line to runner\\agents.json (AGENTS.md says how)");
            return;
        }
        Py.Start("runner\\run.py " + Py.Quote(game) + " --agent claude-code" + opts);
        SetStatus("started at " + TargetHz() + " frames a second: the AI launches the game and tours it; you can walk away");
        RefreshNow();
    }

    void ShareTour() {
        string game = Game();
        if (game == null) return;
        int code;
        string text = Py.Run("-m engine.cli share " + Py.Quote(game) + " --json", out code, 60000);
        var d = code == 0 ? Json.Obj(Json.Parse(text.Trim())) : null;
        if (d == null) { SetStatus("the report could not be made: " + text.Trim()); return; }
        string body = Json.Str(Get(d, "body")), url = Json.Str(Get(d, "url"));
        var f = new Form { Text = "Share this tour", ClientSize = new Size(980, 560), BackColor = Back, ForeColor = Text1,
                           Font = Font, StartPosition = FormStartPosition.CenterParent, MinimizeBox = false, MaximizeBox = false };
        var say = new Label { Text = "This is everything that would be sent, word for word (your login, home folder, PC name and "
                              + "e-mail addresses are already taken out). \"Open GitHub\" opens it as a ready-filled report in your "
                              + "browser: you send it there yourself, with your GitHub account. Nothing is sent from here.",
                              Bounds = new Rectangle(14, 10, 950, 44), ForeColor = Text2 };
        var box = new TextBox { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Text = body.Replace("\n", "\r\n"),
                                Bounds = new Rectangle(14, 58, 950, 444), BackColor = Color.FromArgb(20, 22, 30), ForeColor = Text1,
                                Font = new Font("Consolas", 9f), BorderStyle = BorderStyle.FixedSingle };
        var go = new Button { Text = "Open GitHub to send it", Bounds = new Rectangle(14, 512, 220, 34), DialogResult = DialogResult.OK,
                              FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(40, 90, 130), ForeColor = Color.White };
        var no = new Button { Text = "Cancel", Bounds = new Rectangle(246, 512, 120, 34), DialogResult = DialogResult.Cancel,
                              FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(52, 58, 80), ForeColor = Color.White };
        f.Controls.AddRange(new Control[] { say, box, go, no });
        f.AcceptButton = go; f.CancelButton = no;
        if (Program.TestDir != null) { SetStatus("share: the report was made (" + body.Length + " characters)"); return; }
        if (f.ShowDialog(this) == DialogResult.OK) {
            System.Diagnostics.Process.Start(url);
            SetStatus("opened the report on GitHub: press Submit there to send it (thank you!)");
        }
    }

    void StartLearn() {
        string name = learnName.Text.Trim();
        // 0.1.14 (F-390): the hint is a box of its own, so the line at the bottom keeps what it said
        if (name.Length < 3) {
            MessageBox.Show(this, "Type the new game's name in the box first (as it is called on Steam, or its folder's name).",
                            "Learn a new game", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }
        if (agents.SelectedIndex != 0) { SetStatus("other AI agents are untested: see AGENTS.md"); return; }
        if (Program.TestDir == null && MessageBox.Show(this, "Learn makes a game pack for " + name + ", a game with no pack yet: "
                + "an AI reads the game's notes and folders (nothing is launched or changed) and drafts the pack, marking "
                + "every guess for you to check.\n\nIt runs on your own AI account (a few minutes of it). Go on?",
                "Learn a new game", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
        Py.Start("runner\\run.py --learn " + Py.Quote(name));
        learnTicks = 0;
        SetStatus("learning " + name + ": the AI reads its notes and folders and drafts a pack (it shows in the Game list as a draft)");
    }

    void Background(string saying, string flag) {
        string game = Game();
        if (game == null || busy != null) return;
        busy = saying;
        SetStatus(saying);
        RefreshNow();
        var t = new Thread(() => {
            int code;
            string said = Py.Run("runner\\run.py " + Py.Quote(game) + " " + flag, out code, 15 * 60 * 1000).Trim();
            BeginInvoke((Action)(() => {
                busy = null;
                SetStatus(said.Length > 0 ? said.Replace("\r", "").Replace("\n", "; ") : "done");
                RefreshNow();
            }));
        });
        t.IsBackground = true;
        t.Start();
    }

    void SetStatus(string s) {
        lastAction = s;
        if (status.Text != s) { status.Text = s; tip.SetToolTip(status, s); }
        WriteTestState(where.Text);
    }

    void WriteTestState(string progress) {
        if (Program.TestDir == null) return;
        var sb = new StringBuilder("{");
        sb.Append("\"title\":").Append(Json.Write(Text)).Append(",\"games\":[");
        for (int i = 0; i < names.Count; i++) sb.Append(i > 0 ? "," : "").Append(Json.Write(names[i]));
        sb.Append("],\"selected\":").Append(Json.Write(Game() ?? ""));
        sb.Append(",\"start_enabled\":").Append(start.Enabled ? "true" : "false");
        sb.Append(",\"stop_enabled\":").Append(stop.Enabled ? "true" : "false");
        sb.Append(",\"standalone\":").Append(Standalone ? "true" : "false");
        sb.Append(",\"agents\":").Append(agents.Items.Count);
        sb.Append(",\"share_enabled\":").Append(share.Enabled ? "true" : "false");
        sb.Append(",\"share_hwnd\":").Append(share.Handle.ToInt64());
        sb.Append(",\"rules\":").Append(Json.Write(rules.Text));
        sb.Append(",\"headsets\":[");
        for (int i = 0; i < headsetIds.Count; i++) sb.Append(i > 0 ? "," : "").Append(Json.Write(headsetIds[i] ?? ""));
        sb.Append("],\"headset\":").Append(Json.Write(HeadsetId() ?? ""));
        sb.Append(",\"found\":").Append(Json.Write(found.Text));
        sb.Append(",\"targets\":[");
        for (int i = 0; i < Targets.Length; i++) sb.Append(i > 0 ? "," : "").Append(Targets[i]);
        sb.Append("],\"target\":").Append(TargetHz());
        sb.Append(",\"target_hwnd\":").Append(target.Handle.ToInt64());
        sb.Append(",\"progress\":").Append(Json.Write(progress));
        sb.Append(",\"last_action\":").Append(Json.Write(lastAction));
        sb.Append(",\"stop_hwnd\":").Append(stop.Handle.ToInt64());
        sb.Append(",\"run_choice\":").Append(Json.Write(Standalone ? RunChoice : ""));
        sb.Append(",\"no_ai_choice\":").Append(Json.Write(agents.Items.Count > 1 ? agents.Items[1].ToString() : agents.Items.Count > 0 ? agents.Items[0].ToString() : ""));
        sb.Append(",\"guide_line\":").Append(Json.Write(guideId != null ? where.Text : ""));
        sb.Append(",\"guide_buttons\":[");
        for (int i = 0; i < guideButtons.Count; i++) sb.Append(i > 0 ? "," : "").Append(Json.Write(guideButtons[i]));
        sb.Append("],\"guide_hwnds\":[").Append(guide1.Handle.ToInt64()).Append(",").Append(guide2.Handle.ToInt64()).Append("]");
        sb.Append(",\"topmost\":").Append(TopMost ? "true" : "false");
        sb.Append(",\"start_game_visible\":").Append(startGame.Visible ? "true" : "false");
        sb.Append(",\"frozen_visible\":").Append(frozenBtn.Visible ? "true" : "false");
        sb.Append(",\"find_game_visible\":").Append(findGame.Visible ? "true" : "false");
        sb.Append(",\"find_game_right\":").Append(findGame.Right).Append(",\"agents_left\":").Append(agents.Left);
        sb.Append(",\"frozen_hwnd\":").Append(frozenBtn.Handle.ToInt64());
        sb.Append(",\"frozen_text\":").Append(Json.Write(frozenBtn.Text));
        sb.Append(",\"guide_line_right\":").Append(where.Right).Append(",\"guide_line_bottom\":").Append(where.Bottom);
        sb.Append(",\"guide_button_left\":").Append(guide1.Left).Append(",\"why_top\":").Append(last.Top);
        sb.Append(",\"guide_line_top\":").Append(where.Top).Append(",\"rules_bottom\":").Append(rules.Bottom);
        sb.Append(",\"why_bottom\":").Append(last.Bottom).Append(",\"result_top\":").Append(result.Top);
        sb.Append(",\"main_hwnd\":").Append(Handle.ToInt64()).Append("}");
        try {
            string path = Path.Combine(Program.TestDir, "window-state.json"), tmp = path + ".tmp";
            File.WriteAllText(tmp, sb.ToString());
            if (File.Exists(path)) File.Delete(path);
            File.Move(tmp, path);
        } catch (IOException) { }
    }
}
