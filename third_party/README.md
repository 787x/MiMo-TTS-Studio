NLayer 3.1.1 is a managed MP3 decoder used for complete frame validation on Linux.
Its NuGet package declares MIT but omits the license file. `NLayer.LICENSE` is
the upstream license from the exact NuGet repository commit:
https://github.com/naudio/NLayer/blob/491a8517a7406caf39fc28c4410eff21b9e6ab78/LICENSE

The build copies this notice into the FPK alongside runtime/other dependency
licenses. No NAudio/Windows playback dependency or ffmpeg runtime is included.

## Agent dependencies

`ModelContextProtocol` / `ModelContextProtocol.Core` 2.5.0: exact NuGet repository commit `4e4544d127659e0966aeaa404c12932cc0e1572f`, upstream `LICENSE` and `THIRD-PARTY-NOTICES.txt` saved as ModelContextProtocol.LICENSE / .NOTICES (Apache-2.0 plus retained MIT contributions; full upstream notices preserved). No source copied from SeleVox.

`Microsoft.Extensions.AI.Abstractions` 11.1.0: exact NuGet repository commit `ec513f282588f3913b27da41b51bca01c333b3a7`, dotnet/extensions `LICENSE` saved as Microsoft.Extensions.AI.Abstractions.LICENSE (MIT). Other restored package/runtime license files are collected by scripts/notices.py from both exact project.assets.json files into FPK server/licenses. Build fails on any missing license.
