// Tiny self-contained canvas mini-game for verifying Halcyon v0.3.0 game mode on Windows (C# 5).
// Three purely painted objectives (zero UI Automation controls):
//   1. Click the red circle near normalized (250, 300)  -> CLICK:OK
//   2. Drag the blue square from (250, 700) into the yellow target box at (750, 700) -> DRAG:OK
//   3. Hold D (or Right arrow) to drive the green player square past the finish line x=700 -> HOLD:OK
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

static class GameApp {
  class CanvasForm : Form {
    bool clickOk, dragOk, holdOk;
    bool dragging;
    PointF bluePos = new PointF(0.25f, 0.70f);
    PointF greenPos = new PointF(0.15f, 0.50f);
    bool rightDown;
    Timer tick;

    public CanvasForm() {
      ClientSize = new Size(800, 600);
      FormBorderStyle = FormBorderStyle.FixedSingle;
      MaximizeBox = false;
      StartPosition = FormStartPosition.CenterScreen;
      DoubleBuffered = true;
      KeyPreview = true;
      UpdateTitle();

      tick = new Timer();
      tick.Interval = 30;
      tick.Tick += delegate(object s, EventArgs e) {
        if (rightDown && !holdOk) {
          greenPos.X = Math.Min(0.88f, greenPos.X + 0.032f);
          if (greenPos.X >= 0.70f) { holdOk = true; UpdateTitle(); }
          Invalidate();
        }
      };
      tick.Start();
    }

    void UpdateTitle() {
      string c = clickOk ? "CLICK:OK" : "CLICK:NO";
      string d = dragOk ? "DRAG:OK" : "DRAG:NO";
      string h = holdOk ? "HOLD:OK" : "HOLD:NO";
      string w = (clickOk && dragOk && holdOk) ? " WIN" : "";
      Text = "GameApp | " + c + " " + d + " " + h + w;
    }

    protected override void OnKeyDown(KeyEventArgs e) {
      if (e.KeyCode == Keys.D || e.KeyCode == Keys.Right) rightDown = true;
      base.OnKeyDown(e);
    }

    protected override void OnKeyUp(KeyEventArgs e) {
      if (e.KeyCode == Keys.D || e.KeyCode == Keys.Right) rightDown = false;
      base.OnKeyUp(e);
    }

    protected override void OnDeactivate(EventArgs e) {
      rightDown = false;
      dragging = false;
      base.OnDeactivate(e);
    }

    protected override void OnMouseDown(MouseEventArgs e) {
      float nx = (float)e.X / Math.Max(1, ClientSize.Width);
      float ny = (float)e.Y / Math.Max(1, ClientSize.Height);
      // 1. Red circle around (0.25, 0.30)
      float dx = nx - 0.25f, dy = ny - 0.30f;
      if (dx * dx + dy * dy <= 0.08f * 0.08f) {
        clickOk = true;
        UpdateTitle();
        Invalidate();
      }
      // 2. Blue square around bluePos
      if (!dragOk && Math.Abs(nx - bluePos.X) <= 0.07f && Math.Abs(ny - bluePos.Y) <= 0.09f) {
        dragging = true;
      }
      base.OnMouseDown(e);
    }

    protected override void OnMouseMove(MouseEventArgs e) {
      if (dragging && !dragOk) {
        bluePos.X = Math.Max(0.05f, Math.Min(0.95f, (float)e.X / Math.Max(1, ClientSize.Width)));
        bluePos.Y = Math.Max(0.05f, Math.Min(0.95f, (float)e.Y / Math.Max(1, ClientSize.Height)));
        Invalidate();
      }
      base.OnMouseMove(e);
    }

    protected override void OnMouseUp(MouseEventArgs e) {
      if (dragging) {
        dragging = false;
        if (Math.Abs(bluePos.X - 0.75f) <= 0.12f && Math.Abs(bluePos.Y - 0.70f) <= 0.12f) {
          dragOk = true;
          bluePos = new PointF(0.75f, 0.70f);
          UpdateTitle();
        }
        Invalidate();
      }
      base.OnMouseUp(e);
    }

    protected override void OnPaint(PaintEventArgs e) {
      Graphics g = e.Graphics;
      g.SmoothingMode = SmoothingMode.AntiAlias;
      g.Clear(Color.FromArgb(24, 28, 36));
      int w = ClientSize.Width, h = ClientSize.Height;
      using (Font font = new Font("Segoe UI", 14, FontStyle.Bold))
      using (Pen dash = new Pen(Color.Gold, 4))
      using (Pen line = new Pen(Color.LimeGreen, 4)) {
        dash.DashStyle = DashStyle.Dash;
        line.DashStyle = DashStyle.Dash;

        // Top status banner
        string status = (clickOk && dragOk && holdOk) ? "ALL DONE - WIN!" : "1:Click Red  2:Drag Blue->Yellow  3:Hold D->Line";
        g.DrawString(status, font, Brushes.White, 28, 22);

        // 1. Click target circle at (0.25, 0.30)
        int cx = (int)(w * 0.25f), cy = (int)(h * 0.30f);
        g.FillEllipse(clickOk ? Brushes.LimeGreen : Brushes.Crimson, cx - 44, cy - 44, 88, 88);
        g.DrawString(clickOk ? "OK" : "CLICK", font, Brushes.White, cx - 28, cy - 12);

        // 3. Hold D runner lane at y=0.50, finish line at x=0.70
        int fx = (int)(w * 0.70f);
        g.DrawLine(line, fx, (int)(h * 0.42f), fx, (int)(h * 0.58f));
        g.DrawString(holdOk ? "HOLD OK" : "HOLD D ->", font, Brushes.LightGreen, fx - 40, (int)(h * 0.38f));
        int gx = (int)(w * greenPos.X), gy = (int)(h * greenPos.Y);
        g.FillRectangle(Brushes.MediumSeaGreen, gx - 26, gy - 26, 52, 52);

        // 2. Drag target box at (0.75, 0.70) and blue square
        int tx = (int)(w * 0.75f), ty = (int)(h * 0.70f);
        g.DrawRectangle(dragOk ? Pens.LimeGreen : dash, tx - 52, ty - 52, 104, 104);
        g.DrawString(dragOk ? "OK" : "DROP", font, Brushes.Gold, tx - 28, ty - 12);
        int bx = (int)(w * bluePos.X), by = (int)(h * bluePos.Y);
        g.FillRectangle(dragOk ? Brushes.LimeGreen : Brushes.DodgerBlue, bx - 34, by - 34, 68, 68);
        g.DrawString(dragOk ? "OK" : "DRAG", font, Brushes.White, bx - 28, by - 12);
      }
    }
  }

  [STAThread]
  static void Main() {
    Application.EnableVisualStyles();
    Application.Run(new CanvasForm());
  }
}
