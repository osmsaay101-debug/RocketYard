// G-64: the mirror without starting the game: its picture fits the glass, the tool lies in the body's hand, everything is put back.
// UnrealEditor-Cmd RocketYard.uproject -nullrhi -ExecCmds="Automation RunTests RocketYard.DormMirror; Quit"
// With -RenderOffScreen -RYMirrorPicture=<file.png> instead of -nullrhi it also writes what the mirror shows.
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AIController.h"
#include "Activities/DormMirror.h"
#include "Animation/AnimSequence.h"
#include "AssetCompilingManager.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "ContentStreaming.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "ImageUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "ShaderCompiler.h"
#include "TextureResource.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYDormMirrorTest, "RocketYard.DormMirror", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FRYDormMirrorTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYDormMirrorTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	// He stands a step in front of the glass and looks at it
	ACH_Prisoner* P = World->SpawnActor<ACH_Prisoner>(ACH_Prisoner::StaticClass(), FVector(120.0, 0.0, 88.0), FRotator(0.0, 180.0, 0.0), Always);
	AController* Mind = World->SpawnActor<AAIController>(AAIController::StaticClass(), FTransform::Identity, Always);
	ADormMirror* M = World->SpawnActor<ADormMirror>(ADormMirror::StaticClass(), FVector(0.0, 0.0, 135.0), FRotator::ZeroRotator, Always);
	if (TestNotNull(TEXT("prisoner"), P) && TestNotNull(TEXT("controller"), Mind) && TestNotNull(TEXT("mirror"), M) && TestNotNull(TEXT("material of the glass"), M->GlassMaterial.Get()))
	{
		P->Controller = Mind; // no possession: only his own view is needed
		USkeletalMeshComponent* Body = P->GetMesh();
		if (USkeletalMesh* Look = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Art/Characters/G50/SK_Prisoner_G50_1.SK_Prisoner_G50_1")))
		{
			Body->SetSkeletalMesh(Look); // the look comes with BeginPlay
			for (int32 i = 0; i < Body->GetNumMaterials(); ++i) { Body->SetMaterial(i, Look->GetMaterials()[i].MaterialInterface); }
		}
		UAnimSequence* Hold = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Idle_Hold"));
		Body->PlayAnimation(Hold, false);
		Body->SetPosition(0.5f, false);
		Body->TickAnimation(0.f, false);
		Body->RefreshBoneTransforms();
		const EVisibilityBasedAnimTickOption AnimBefore = Body->VisibilityBasedAnimTickOption;
		const FVector Eye = P->FindComponentByClass<UCameraComponent>()->GetComponentLocation();

		// ---- 1. From eyes all over the cell the four edges of the glass are the four edges of the picture
		double Worst = 0.0;
		for (const FVector& E : { Eye, FVector(20.0, 90.0, 160.0), FVector(350.0, -140.0, 175.0), FVector(60.0, 0.0, 100.0) })
		{
			M->ReflectNow(E, P);
			const FVector Behind = M->Eyes->GetComponentLocation();
			Worst = FMath::Max(Worst, FVector::Dist(Behind, FVector(-E.X, E.Y, E.Z)));
			for (int32 i = 0; i < 4; ++i)
			{
				const double Y = i & 1 ? 1.0 : -1.0, Z = i & 2 ? 1.0 : -1.0;
				const FVector Corner = M->GetActorLocation() + FVector(0.0, Y * ADormMirror::HalfSize.X, Z * ADormMirror::HalfSize.Y) - Behind;
				const FVector4 On = M->Eyes->CustomProjectionMatrix.TransformFVector4(FVector4(Corner.Y, Corner.Z, Corner.X, 1.0));
				Worst = FMath::Max3(Worst, FMath::Abs(On.X / On.W - Y), FMath::Abs(On.Y / On.W - Z));
				TestTrue(TEXT("the glass itself is cut away"), On.Z / On.W > 1.0);
			}
		}
		AddInfo(FString::Printf(TEXT("picture off the glass by %.6f at most"), Worst));
		TestTrue(TEXT("the picture fits the glass"), Worst < 1e-3);

		// ---- 2. Empty hands, then a pickaxe
		TestEqual(TEXT("empty hands: no copy"), M->ToolCopies.Num(), 0);
		UCOMP_PrisonerTools* Tools = P->GetToolsComponent();
		Tools->Server_EquipToolSlot(1);
		for (int32 i = 0; i < 30; ++i) { Tools->TickComponent(1.f / 60.f, LEVELTICK_All, nullptr); }
		M->ReflectNow(Eye, P);
		FTransform InHand;
		FName Bone;
		UStaticMeshComponent* Held = Tools->GetViewToolOnBody(InHand, Bone);
		if (TestNotNull(TEXT("the tool is in his own view"), Held) && TestTrue(TEXT("a copy for the mirror"), M->ToolCopies.Num() > 0))
		{
			UStaticMeshComponent* Copy = M->ToolCopies[0];
			TestTrue(TEXT("the floating tool is not in the picture"), M->Eyes->HiddenComponents.Contains(Held));
			TestTrue(TEXT("only the mirror sees the copy"), Copy->bVisibleInSceneCaptureOnly && Copy->IsVisible() && !M->Eyes->HiddenActors.Contains(M));
			const double FromHand = FVector::Dist(Copy->Bounds.Origin, Body->GetSocketLocation(Bone));
			AddInfo(FString::Printf(TEXT("copy %s: %.1f cm from the hand, size %.1f"), *GetNameSafe(Copy->GetStaticMesh()), FromHand, Copy->Bounds.SphereRadius));
			TestTrue(TEXT("the copy lies in the hand"), FromHand < Copy->Bounds.SphereRadius && Copy->Bounds.SphereRadius < 120.0);
		}

		FString File;
		if (FParse::Value(FCommandLine::Get(), TEXT("RYMirrorPicture="), File) && FApp::CanEverRender())
		{
			if (ADirectionalLight* Sun = World->SpawnActor<ADirectionalLight>(Eye, FRotator(-40.0, 150.0, 0.0), Always))
			{
				Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
				Sun->GetLightComponent()->SetIntensity(2.f);
			}
			for (int32 i = 0; i < 8; ++i)
			{
				M->ReflectNow(Eye, P);
				FlushRenderingCommands();
				FAssetCompilingManager::Get().FinishAllCompilation();
				if (GShaderCompilingManager) { GShaderCompilingManager->FinishAllCompilation(); }
				IStreamingManager::Get().StreamAllResources(3.f);
			}
			FlushRenderingCommands();
			TArray<FLinearColor> Light;
			if (M->Picture->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(Light))
			{
				TArray<FColor> Pixels;
				for (const FLinearColor& C : Light) { Pixels.Add(FLinearColor(C.R, C.G, C.B, 1.f).ToFColorSRGB()); }
				FImageUtils::SaveImageByExtension(*File, FImageView(Pixels.GetData(), M->Picture->SizeX, M->Picture->SizeY));
			}
		}

		// ---- 3. He walks away
		TestTrue(TEXT("his bones move for the mirror"), Body->VisibilityBasedAnimTickOption == EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones && Body->LightingChannels.bChannel1);
		TestTrue(TEXT("the light is on"), M->FaceLight->IsVisible());
		M->Tick(1.f); // no local player here: nobody looks into it
		TestTrue(TEXT("his body is as before"), Body->VisibilityBasedAnimTickOption == AnimBefore && !Body->LightingChannels.bChannel1 && Body->LightingChannels.bChannel0);
		TestTrue(TEXT("mirror off, picture given back"), M->ToolCopies.Num() == 0 && !M->FaceLight->IsVisible() && !M->Picture && M->Amount == 0.f);
	}
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
