using System.Reflection;
using HarmonyLib;
using Keen.VRage.Core.EngineComponents;
using Keen.VRage.Core.Render.Materials.Templates;
using Keen.VRage.Library.Definitions;
using Keen.VRage.Library.Filesystem;
using Keen.VRage.Library.Filesystem.StorageManagers;
using Keen.VRage.Library.Utils;
using SE2Core;

namespace SE2AnimalsOfVerdure.Game;

/// <summary>
/// The animals' models, textures and materials. No game file is touched: they sit in Content\Animals beside this DLL and
/// are merged into the list of world definitions when the game asks for it.
/// </summary>
internal static class Content
{
    private const string WorldSet = "World", Mount = "se2animalsofverdure";

    private readonly record struct Entry(Guid Id, string File, bool Material);

    private static readonly object Gate = new();
    private static Entry[] _entries = [];
    private static MethodBase? _fileHandle;
    private static PropertyInfo? _nativeFiles;
    private static FieldInfo? _mountedLists, _locatorList;

    public static string Folder => Path.Combine(Path.GetDirectoryName(typeof(Content).Assembly.Location) ?? AppContext.BaseDirectory, "Content", "Animals");
    /// <summary>The world that is loading or loaded has our materials.</summary>
    public static volatile bool Ready;

    public static Guid Model(string name) => _entries.First(e => e.File == name + ".vrm").Id;

    public static void Declare(Feature f)
    {
        f.Postfix(typeof(ProjectBasedDefinitionSetManagerComponent), "GetDefinitionLocator", typeof(Content), nameof(LocatorPostfix));
        _mountedLists = f.NeedField(typeof(ProjectBasedDefinitionSetManagerComponent), "_mountedLists");
        _fileHandle = f.NeedMethod(typeof(FileHandle), "CreateNormalizedFileHandle", new[] { typeof(RootPath), typeof(string) });
        _nativeFiles = f.NeedProperty("Keen.VRage.Library.Filesystem.NativeFileSystem", "Instance");
        _locatorList = typeof(DefinitionListLocator).GetFields(BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public).FirstOrDefault(x => x.FieldType == typeof(DefinitionList));
        f.Need("the list inside DefinitionListLocator", () => _locatorList != null);

        var manifest = Path.Combine(Folder, "manifest.txt");
        f.Need("file Content\\Animals\\manifest.txt", () => File.Exists(manifest));
        if (!File.Exists(manifest))
            return;
        _entries = File.ReadAllLines(manifest).Where(l => l.Length > 0 && l[0] != '#').Select(l => l.Split(" | ")).Select(p => new Entry(Guid.Parse(p[0]), p[1], p[2] == "material")).ToArray();
        foreach (var e in _entries)
            f.Need($"file Content\\Animals\\{e.File}", () => File.Exists(Path.Combine(Folder, e.File)));
    }

    /// <summary>Runs after every other plugin's patch and adds to their result, so that all their things stay.</summary>
    [HarmonyPriority(Priority.Last)]
    private static void LocatorPostfix(string setName, ProjectBasedDefinitionSetManagerComponent __instance, ref IDefinitionObjectBuilderLocator __result)
    {
        if (setName != WorldSet)
            return;
        var before = __result;
        __result = Hooks.Models.Run(() => { lock (Gate) return WithOurs(__instance, before); }, before);
    }

    private static IDefinitionObjectBuilderLocator WithOurs(ProjectBasedDefinitionSetManagerComponent manager, IDefinitionObjectBuilderLocator before)
    {
        var world = before is DefinitionListLocator l
            ? (DefinitionList)_locatorList!.GetValue(l)!
            : ((Dictionary<string, DefinitionList>)_mountedLists!.GetValue(manager)!)[WorldSet];
        var ours = _entries.Where(e => e.Material && !world.Definitions.ContainsKey(e.Id)).ToList();
        if (ours.Count == 0)
        {
            Ready = true;
            return before; // already in the list
        }
        RegisterFiles();
        var merged = world.MergeWith(new DefinitionList(ours.Select(e => new DefinitionLoadingData(e.Id, typeof(PBRMaterialDefinition))).ToArray()), out _);
        Log.Write($"{ours.Count} materials added to the world's definitions.");
        Ready = true;
        return new DefinitionListLocator(merged);
    }

    /// <summary>Makes our folder readable through the game's own file system and names each file's GUID.</summary>
    private static void RegisterFiles()
    {
        var content = ContentStorageManager.Instance;
        var cache = Singleton<FileSystem>.Instance.ContentCache;
        if (!content.FileExists(Path.Combine(Mount, "manifest.txt")))
            content.MountPath(Mount, new LocalFileReader(Folder, (IFileReader)_nativeFiles!.GetValue(null)!), ignoreCaches: true);
        foreach (var e in _entries)
        {
            Guid guid = e.Id;
            var handle = new ResourceHandle(in guid);
            if (!cache.TryTranslateResourceHandle(handle, out _))
                cache.SetMapping(handle, (FileHandle)_fileHandle!.Invoke(null, new object[] { RootPath.Content, Path.Combine(Mount, e.File) })!);
        }
    }
}
