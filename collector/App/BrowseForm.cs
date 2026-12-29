namespace MicaCollector;

internal sealed class BrowseForm : Form
{
    readonly TreeView tree = new() { Dock = DockStyle.Fill, CheckBoxes = true, HideSelection = false };
    readonly Button accept = new() { Text = "添加勾选项", AutoSize = true };
    readonly Dictionary<string, BrowseItem> selected = [];
    readonly HashSet<string> existing;
    readonly IReader reader;
    bool loading;
    public IEnumerable<BrowseItem> Selected => selected.Values;

    public BrowseForm(IReader reader, Tag[] tags)
    {
        this.reader = reader;
        existing = tags.Select(t => t.ItemID).ToHashSet();
        Text = "浏览变量";
        Size = new Size(790, 580);
        var layout = Ui.Stack();
        var search = new TextBox { Width = 300, PlaceholderText = "在已加载的名称或位号中查找" };
        layout.Add(Ui.Row(search, Ui.Button("查找下一个", () =>
        {
            var nodes = Flatten(tree.Nodes).ToList();
            int start = nodes.IndexOf(tree.SelectedNode!) + 1;
            var match = nodes.Skip(start).Concat(nodes.Take(start)).FirstOrDefault(n =>
                n.Text.Contains(search.Text, StringComparison.OrdinalIgnoreCase));
            if (match == null) MessageBox.Show("已加载的列表中没有符合项");
            else { tree.SelectedNode = match; match.EnsureVisible(); }
            return Task.CompletedTask;
        }), Ui.Button("勾选全部符合项", () =>
        {
            // 查找框留空就是已加载的全部变量。到上限就停，不会超出。
            tree.BeginUpdate();
            try
            {
                foreach (var node in Flatten(tree.Nodes).Where(n => !n.Checked && n.Tag is BrowseItem { Variable: true } item &&
                    !existing.Contains(item.Id) && n.Text.Contains(search.Text, StringComparison.OrdinalIgnoreCase)))
                {
                    if (selected.Count + existing.Count >= PointFile.MaxPoints)
                    {
                        MessageBox.Show($"已到每路 {PointFile.MaxPoints} 点的上限，其余的没有勾选。");
                        break;
                    }
                    node.Checked = true;
                }
            }
            finally { tree.EndUpdate(); }
            return Task.CompletedTask;
        }), accept));
        layout.Add(tree, true);
        Controls.Add(layout);
        accept.Click += (_, _) => DialogResult = DialogResult.OK;
        tree.BeforeCheck += (_, e) => e.Cancel = e.Node?.Tag is not BrowseItem { Variable: true } item || existing.Contains(item.Id);
        tree.AfterCheck += (_, e) =>
        {
            if (e.Node?.Tag is not BrowseItem item) return;
            if (e.Node.Checked) selected[item.Id] = item;
            else selected.Remove(item.Id);
            accept.Enabled = selected.Count + existing.Count <= PointFile.MaxPoints;
            Text = $"已选 {selected.Count} 个新变量，已有 {existing.Count} 个，上限 {PointFile.MaxPoints} 个";
        };
        Shown += async (_, _) => await LoadItems(null);
        tree.BeforeExpand += async (_, e) =>
        {
            if (e.Node?.Nodes.Count == 1 && e.Node.Nodes[0].Tag == null)
            {
                e.Cancel = true;
                await LoadItems(e.Node);
            }
        };
        FormClosing += (_, e) => e.Cancel = loading;
    }

    static IEnumerable<TreeNode> Flatten(TreeNodeCollection nodes)
    {
        foreach (TreeNode node in nodes)
        {
            yield return node;
            foreach (var child in Flatten(node.Nodes)) yield return child;
        }
    }

    async Task LoadItems(TreeNode? parent)
    {
        if (loading) return;
        loading = true;
        UseWaitCursor = true;
        try
        {
            var id = (parent?.Tag as BrowseItem)?.Id;
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(60));
            var items = await Task.Run(() => reader.BrowseAsync(id, timeout.Token));
            var nodes = parent?.Nodes ?? tree.Nodes;
            tree.BeginUpdate();
            nodes.Clear();
            foreach (var item in items)
            {
                var node = nodes.Add(item.Id == item.Name ? item.Id : $"{item.Name}   ({item.Id})");
                node.Tag = item;
                if (existing.Contains(item.Id)) node.ForeColor = SystemColors.GrayText;
                if (reader is UaReader) node.Nodes.Add("展开加载");
            }
            parent?.Expand();
        }
        catch (Exception ex) { MessageBox.Show(ex.Message, "浏览失败"); }
        finally { tree.EndUpdate(); UseWaitCursor = false; loading = false; }
    }
}
