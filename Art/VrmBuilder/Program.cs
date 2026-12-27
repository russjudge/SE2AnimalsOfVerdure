// VrmBuilder <Game2 folder> inspect <file.vrm>
// VrmBuilder <Game2 folder> build <mesh.bin> <out.vrm>
using System.Runtime.InteropServices;
using System.Runtime.Loader;
AppContext.SetData("Keen.VRage.Library.DefaultMetadataContextAssemblies", "VRage.Core;VRage.Core.Game;VRage.Physics");
var game = args[0];
AssemblyLoadContext.Default.Resolving += (c, n) => { var p = Path.Combine(game, n.Name + ".dll"); return File.Exists(p) ? c.LoadFromAssemblyPath(p) : null; };
AssemblyLoadContext.Default.ResolvingUnmanagedDll += (a, n) => { foreach (var f in new[] { n, n + ".dll" }) if (NativeLibrary.TryLoad(Path.Combine(game, f), out var h)) return h; return 0; };
return Vrm.Run(args[1..]);
