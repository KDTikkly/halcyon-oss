// A window that paints everything itself, so UI Automation finds nothing to operate. For testing see, picture and tap.
// C# 5: csc /target:winexe /r:System.Windows.Forms.dll /r:System.Drawing.dll PaintedApp.cs
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

class PaintedApp : Form {
  static readonly Rectangle Next = new Rectangle(40, 40, 170, 48), Delete = new Rectangle(250, 40, 130, 48), Gear = new Rectangle(40, 190, 28, 28);
  readonly Font font = new Font("Segoe UI", 14);
  readonly System.Windows.Forms.Timer life = new System.Windows.Forms.Timer();
  string state = "ready";

  PaintedApp() {
    Text = "Painted app";
    ClientSize = new Size(640, 420);
    FormBorderStyle = FormBorderStyle.FixedSingle;
    MaximizeBox = false;
    StartPosition = FormStartPosition.CenterScreen;
    BackColor = Color.White;
    DoubleBuffered = true;
    life.Interval = 180000;
    life.Tick += delegate(object sender, EventArgs e) { Close(); };
    life.Start();
  }

  protected override void OnPaint(PaintEventArgs e) {
    base.OnPaint(e);
    Graphics g = e.Graphics;
    Box(g, Next, "Next page");
    Box(g, Delete, "Delete");
    TextRenderer.DrawText(g, "Mail: fake.user@example.com", font, new Point(40, 120), Color.Black);
    DrawGear(g);
    TextRenderer.DrawText(g, "State: " + state, font, new Point(40, 370), Color.Black);
  }

  void Box(Graphics g, Rectangle r, string label) {
    using (Brush fill = new SolidBrush(Color.FromArgb(230, 230, 230))) g.FillRectangle(fill, r);
    g.DrawRectangle(Pens.DimGray, r);
    TextRenderer.DrawText(g, label, font, r, Color.Black, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
  }

  void DrawGear(Graphics g) {
    PointF[] teeth = new PointF[32];
    float cx = Gear.X + Gear.Width / 2f, cy = Gear.Y + Gear.Height / 2f;
    for (int i = 0; i < teeth.Length; i++) {
      double angle = (i - 0.5) * Math.PI / 16;
      float radius = i % 4 < 2 ? 14 : 10;
      teeth[i] = new PointF(cx + radius * (float)Math.Cos(angle), cy + radius * (float)Math.Sin(angle));
    }
    g.SmoothingMode = SmoothingMode.AntiAlias;
    g.FillPolygon(Brushes.Black, teeth);
    g.FillEllipse(Brushes.White, cx - 4, cy - 4, 8, 8);
    g.SmoothingMode = SmoothingMode.Default;
  }

  protected override void OnMouseDown(MouseEventArgs e) {
    base.OnMouseDown(e);
    if (Next.Contains(e.Location)) state = "page 2";
    else if (Delete.Contains(e.Location)) state = "deleted";
    else if (Gear.Contains(e.Location)) state = "icon";
    else return;
    Invalidate();
  }

  [STAThread]
  static void Main() {
    Application.EnableVisualStyles();
    Application.Run(new PaintedApp());
  }
}
