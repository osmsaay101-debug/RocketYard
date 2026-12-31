using UnrealBuildTool;

public class RocketYard : ModuleRules
{
	public RocketYard(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicIncludePaths.Add(ModuleDirectory);

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"EnhancedInput",
			"NetCore",
			"OnlineSubsystem",
			"OnlineSubsystemUtils",
			"AIModule",
			"NavigationSystem",
			"UMG",
			"MediaAssets",
			"ProceduralMeshComponent",
			"AnimGraphRuntime",
			"AnimationCore",
			"PhysicsCore"
		});

		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"Slate",
			"SlateCore",
			"RenderCore",
			"RHI",
			"MoviePlayer", // G-364: draws the loading screen while the game thread loads
			"Chaos", // G-156: rays against the collision of a mesh, for the cracks on it
			"Niagara" // G-15: optional Niagara slots on the tactile stations (code fallbacks when empty)
		});
	}
}
