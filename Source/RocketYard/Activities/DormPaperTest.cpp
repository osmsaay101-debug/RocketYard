// G-57: the toilet paper roll without starting the game: turn, tear, run out, new day. With -RYPaperPictures=<folder> also pictures.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.DormPaper; Quit" -unattended -nosplash [-AllowCommandletRendering -RenderOffscreen]
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/DormFixture.h"
#include "AssetCompilingManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "ContentStreaming.h"
#include "Engine/Engine.h"
#include "Engine/PointLight.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ShaderCompiler.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYDormPaperTest, "RocketYard.DormPaper", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace RYDormPaperTestLocal
{
	struct FPaperCamera
	{
		FString Folder;
		USceneCaptureComponent2D* Eye = nullptr;
		UTextureRenderTarget2D* Target = nullptr;

		void Open(UWorld* World, const FActorSpawnParameters& Always)
		{
			if (!FParse::Value(FCommandLine::Get(), TEXT("RYPaperPictures="), Folder) || !FApp::CanEverRender())
			{
				return;
			}
			auto Lamp = [&](const FVector& At, float Lumens)
			{
				if (APointLight* L = World->SpawnActor<APointLight>(At, FRotator::ZeroRotator, Always))
				{
					L->PointLightComponent->SetMobility(EComponentMobility::Movable);
					L->PointLightComponent->SetIntensityUnits(ELightUnits::Lumens);
					L->PointLightComponent->SetIntensity(Lumens);
					L->PointLightComponent->SetAttenuationRadius(700.f);
					L->PointLightComponent->SetSourceRadius(6.f);
				}
			};
			Lamp(FVector(150.0, 110.0, 230.0), 900.f);
			Lamp(FVector(170.0, -160.0, 90.0), 260.f);
			auto Put = [&](const TCHAR* Path, const FVector& At, const FVector& Scale)
			{
				if (AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator, Always))
				{
					A->SetMobility(EComponentMobility::Movable);
					A->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
					A->SetActorScale3D(Scale);
				}
			};
			Put(TEXT("/Game/Art/DormIsland/SM_WallTPDispenser.SM_WallTPDispenser"), FVector::ZeroVector, FVector::OneVector);
			Put(TEXT("/Engine/BasicShapes/Cube.Cube"), FVector(5.0, 0.0, 100.0), FVector(0.1, 6.0, 3.0)); // the wall's face is at x = 10
			Put(TEXT("/Engine/BasicShapes/Cube.Cube"), FVector(150.0, 0.0, -5.0), FVector(4.0, 6.0, 0.1));
			Target = NewObject<UTextureRenderTarget2D>(World);
			Target->InitCustomFormat(900, 900, PF_B8G8R8A8, false);
			Target->TargetGamma = 2.2f;
			Eye = World->SpawnActor<ASceneCapture2D>(FVector::ZeroVector, FRotator::ZeroRotator, Always)->GetCaptureComponent2D();
			Eye->TextureTarget = Target;
			Eye->CaptureSource = SCS_FinalColorLDR;
			Eye->bCaptureEveryFrame = Eye->bCaptureOnMovement = false;
			Eye->bAlwaysPersistRenderingState = true;
			Eye->PostProcessSettings.bOverride_AutoExposureMethod = true;
			Eye->PostProcessSettings.AutoExposureMethod = AEM_Manual;
			Eye->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
			Eye->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
			Eye->PostProcessSettings.bOverride_AutoExposureBias = true;
			Eye->PostProcessSettings.AutoExposureBias = -2.f;
		}

		void Shoot(const TCHAR* Name, const FVector& From, const FVector& To, float Fov)
		{
			if (!Eye)
			{
				return;
			}
			Eye->SetWorldLocationAndRotation(From, (To - From).Rotation());
			Eye->FOVAngle = Fov;
			for (int32 i = 0; i < 12; ++i)
			{
				Eye->CaptureScene();
				if (i < 3) // the first pictures only ask for materials and textures
				{
					FlushRenderingCommands();
					FAssetCompilingManager::Get().FinishAllCompilation();
					if (GShaderCompilingManager) { GShaderCompilingManager->FinishAllCompilation(); }
					IStreamingManager::Get().StreamAllResources(5.f);
				}
			}
			FlushRenderingCommands();
			FImage Picture;
			if (FImageUtils::GetRenderTargetImage(Target, Picture))
			{
				for (FColor& C : Picture.AsBGRA8()) { C.A = 255; }
				FImageUtils::SaveImageByExtension(*(Folder / Name + TEXT(".png")), Picture);
			}
		}
	};
}

bool FRYDormPaperTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYDormPaperTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	ADormFixture* Roll = World->SpawnActorDeferred<ADormFixture>(ADormFixture::StaticClass(), FTransform::Identity, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	Roll->Type = EDormFixture::Paper;
	Roll->Paper.TearsLeft = static_cast<uint8>(Roll->TearsPerRoll);
	Roll->FinishSpawning(FTransform::Identity);
	if (!Roll->HasActorBegunPlay())
	{
		Roll->DispatchBeginPlay();
	}
	if (TestNotNull(TEXT("the roll's mesh and material"), Roll->RollMaterial.Get()) && TestNotNull(TEXT("the sheet's"), Roll->SheetMaterial.Get()))
	{
		auto Wait = [World](float Seconds)
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 60.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 60.f);
			}
		};
		auto Radius = [Roll]() { return Roll->RollMaterial->K2_GetScalarParameterValue(TEXT("Radius")); };
		auto Prompt = [Roll]() { return IInteractableInterface::Execute_GetInteractPrompt(Roll).ToString(); };
		RYDormPaperTestLocal::FPaperCamera Camera;
		Camera.Open(World, Always);
		const FVector Near(62.0, 34.0, 88.0), NearTo(17.0, 0.0, 66.0), Far(118.0, 62.0, 92.0), FarTo(17.0, 0.0, 48.0);
		auto Shoot = [&](const TCHAR* Name)
		{
			Camera.Shoot(*FString::Printf(TEXT("%s_near"), Name), Near, NearTo, 40.f);
			Camera.Shoot(*FString::Printf(TEXT("%s_far"), Name), Far, FarTo, 45.f);
		};

		Wait(0.1f);
		TestFalse(TEXT("a resting roll does not tick"), Roll->IsActorTickEnabled());
		TestEqual(TEXT("prompt of a full roll"), Prompt(), FString(TEXT("[E] Ruloyu Çevir")));
		Shoot(TEXT("1_full"));

		Roll->UsePaper();
		TestEqual(TEXT("prompt while it turns"), Prompt(), FString(TEXT("[E] Kağıdı Kopar")));
		Wait(0.8f);
		const float Early = Roll->ShownLength, Turn = Roll->ShownTurn;
		TestTrue(TEXT("paper runs off and the roll turns"), Early > 10.f && Early < Roll->SheetLength && Turn > 0.5f);
		Shoot(TEXT("2_turning"));
		Wait(Roll->SpinSeconds);
		TestEqual(TEXT("left alone it stops at its full length"), Roll->ShownLength, Roll->SheetLength);
		TestFalse(TEXT("and stands still"), Roll->IsActorTickEnabled());
		TestEqual(TEXT("turning alone costs nothing yet"), static_cast<int32>(Roll->Paper.TearsLeft), Roll->TearsPerRoll);
		Shoot(TEXT("3_hanging"));
		Roll->UsePaper();
		Wait(0.2f);
		Shoot(TEXT("4_torn"));
		Wait(1.f);
		TestEqual(TEXT("one piece less"), static_cast<int32>(Roll->Paper.TearsLeft), Roll->TearsPerRoll - 1);
		TestFalse(TEXT("the piece is gone"), Roll->TornMesh->IsVisible());
		TestFalse(TEXT("nothing moves"), Roll->IsActorTickEnabled());

		float Last = Radius();
		while (Roll->Paper.TearsLeft > 0)
		{
			Roll->UsePaper();
			Wait(Roll->Paper.TearsLeft == 1 ? Roll->SpinSeconds + 0.1f : 0.5f);
			if (Roll->Paper.TearsLeft == 1) { Shoot(TEXT("6_last")); }
			Roll->UsePaper();
			Wait(1.f);
			TestTrue(TEXT("thinner every time"), Radius() < Last - 0.05f);
			AddInfo(FString::Printf(TEXT("%d left: radius %.2f cm"), Roll->Paper.TearsLeft, Radius()));
			Last = Radius();
			if (Roll->Paper.TearsLeft == Roll->TearsPerRoll / 2) { Shoot(TEXT("5_half")); }
		}
		TestEqual(TEXT("prompt of an empty roll"), Prompt(), FString(TEXT("Kağıt Bitti")));
		TestFalse(TEXT("no sheet on an empty roll"), Roll->CordMesh->IsVisible());
		Shoot(TEXT("7_empty"));
		Roll->UsePaper();
		TestTrue(TEXT("an empty roll does nothing"), Roll->Paper.TearsLeft == 0 && !Roll->Paper.bOut);
		Roll->HandlePhaseChanged(EDayPhase::Day);
		Wait(1.f);
		TestTrue(TEXT("a new day: full again, nothing torn"), Roll->Paper.TearsLeft == Roll->TearsPerRoll && !Roll->TornMesh->IsVisible() && Radius() > 5.1f);
	}
	World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought a later test down
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
