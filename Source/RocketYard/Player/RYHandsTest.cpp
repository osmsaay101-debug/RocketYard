// G-55: headless checks of the hands. UnrealEditor-Cmd RocketYard.uproject -nullrhi -ExecCmds="Automation RunTests RocketYard.Hands; Quit"
// With -RenderOffScreen -RYHandsPictures=<folder> instead of -nullrhi it also writes pictures of the first-person view.
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AIController.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "AssetCompilingManager.h"
#include "ContentStreaming.h"
#include "Engine/Texture2D.h"
#include "ShaderCompiler.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/PointLight.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "ImageUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYHandsTest, "RocketYard.Hands", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

namespace RYHandsTestLocal
{
	/** hand_g55.py: joints of a resting hand from the wrist (component axes, cm) and the finger tips of a pose, thumb to little finger */
	struct FKnownHand
	{
		int32 Side;
		ERYHandPose Pose;
		FVector Joint[5][4];
		FVector Tip[5];
	};

	const FKnownHand Known[2] = {
		{ FRYHandRig::Right, ERYHandPose::Grip, {
			{ FVector(-2.372, 2.752, -1.131), FVector(-6.031, 6.328, -3.504), FVector(-9.175, 8.520, -5.746), FVector(-11.877, 9.620, -7.856) },
			{ FVector(-11.480, 5.369, 0.244), FVector(-17.139, 6.369, -0.680), FVector(-20.398, 6.947, -2.095), FVector(-22.876, 7.387, -3.615) },
			{ FVector(-12.242, 2.312, 0.533), FVector(-18.619, 2.815, -0.496), FVector(-22.386, 3.112, -2.190), FVector(-24.940, 3.314, -3.863) },
			{ FVector(-11.735, -0.833, 0.308), FVector(-17.582, -0.936, -0.738), FVector(-21.082, -1.000, -2.456), FVector(-23.535, -1.045, -4.183) },
			{ FVector(-10.728, -3.814, -0.328), FVector(-15.263, -4.536, -1.230), FVector(-17.794, -4.943, -2.543), FVector(-19.900, -5.283, -4.099) } },
			{ FVector(-10.375, 0.408, -10.994), FVector(-9.681, 5.156, -7.978), FVector(-9.187, 2.073, -7.896), FVector(-8.046, -0.967, -7.042), FVector(-7.356, -3.822, -5.936) } },
		{ FRYHandRig::Left, ERYHandPose::Fist, {
			{ FVector(2.372, 2.752, -1.131), FVector(6.031, 6.328, -3.504), FVector(9.175, 8.520, -5.746), FVector(11.877, 9.620, -7.856) },
			{ FVector(11.480, 5.369, 0.244), FVector(17.139, 6.369, -0.680), FVector(20.398, 6.947, -2.095), FVector(22.876, 7.387, -3.615) },
			{ FVector(12.242, 2.312, 0.533), FVector(18.619, 2.815, -0.496), FVector(22.386, 3.112, -2.190), FVector(24.940, 3.314, -3.863) },
			{ FVector(11.735, -0.833, 0.308), FVector(17.582, -0.936, -0.738), FVector(21.082, -1.000, -2.456), FVector(23.535, -1.045, -4.183) },
			{ FVector(10.728, -3.814, -0.328), FVector(15.263, -4.536, -1.230), FVector(17.794, -4.943, -2.543), FVector(19.900, -5.283, -4.099) } },
			{ FVector(9.912, -0.375, -9.546), FVector(7.273, 5.002, -3.386), FVector(7.454, 2.019, -3.072), FVector(6.977, -1.083, -2.582), FVector(6.663, -3.958, -2.527) } } };

	bool Healthy(const TArray<FTransform>& Bones)
	{
		for (const FTransform& B : Bones)
		{
			if (B.ContainsNaN() || !B.GetRotation().IsNormalized())
			{
				return false;
			}
		}
		return true;
	}

	/** With -RYHandsPictures=<folder> and a real renderer: what the player sees, written as PNG files. Changes nothing in the checks. */
	struct FCamera
	{
		FString Folder;
		USceneCaptureComponent2D* Eye = nullptr;
		UTextureRenderTarget2D* Target = nullptr;

		void Open(UWorld* World, ACH_Prisoner* P)
		{
			if (!FParse::Value(FCommandLine::Get(), TEXT("RYHandsPictures="), Folder) || !FApp::CanEverRender())
			{
				return;
			}
			if (IConsoleVariable* Streaming = IConsoleManager::Get().FindConsoleVariable(TEXT("r.TextureStreaming")))
			{
				Streaming->Set(0);
			}
			FActorSpawnParameters Always;
			Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			const FVector At = P->GetPawnViewLocation();
			if (ADirectionalLight* Sun = World->SpawnActor<ADirectionalLight>(At, FRotator(-48.0, 35.0, 0.0), Always))
			{
				Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
				Sun->GetLightComponent()->SetIntensity(6.f);
			}
			if (APointLight* Fill = World->SpawnActor<APointLight>(At + FVector(-60.0, -140.0, 60.0), FRotator::ZeroRotator, Always))
			{
				Fill->PointLightComponent->SetMobility(EComponentMobility::Movable);
				Fill->PointLightComponent->SetIntensity(2600.f);
				Fill->PointLightComponent->SetAttenuationRadius(900.f);
			}
			UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
			for (int32 i = 0; i < 2; ++i) // a floor and a wall
			{
				if (AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(i ? At + FVector(420.0, 0.0, 0.0) : At + FVector(0.0, 0.0, -170.0), FRotator::ZeroRotator, Always))
				{
					A->SetMobility(EComponentMobility::Movable);
					A->GetStaticMeshComponent()->SetStaticMesh(Cube);
					A->SetActorScale3D(i ? FVector(0.2, 20.0, 12.0) : FVector(20.0, 20.0, 0.2));
				}
			}
			Target = NewObject<UTextureRenderTarget2D>(P);
			Target->InitCustomFormat(1280, 720, PF_B8G8R8A8, false);
			Target->TargetGamma = 2.2f;
			ASceneCapture2D* Holder = World->SpawnActor<ASceneCapture2D>(At, FRotator::ZeroRotator, Always);
			Eye = Holder->GetCaptureComponent2D();
			Eye->TextureTarget = Target;
			Eye->CaptureSource = SCS_FinalColorLDR;
			Eye->bCaptureEveryFrame = Eye->bCaptureOnMovement = false;
			Eye->bAlwaysPersistRenderingState = true;
			Eye->FOVAngle = 90.f;
			Eye->PostProcessSettings.bOverride_AutoExposureMethod = true;
			Eye->PostProcessSettings.AutoExposureMethod = AEM_Manual;
			Eye->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
			Eye->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
			Eye->PostProcessSettings.bOverride_AutoExposureBias = true;
			Eye->PostProcessSettings.AutoExposureBias = 0.f;
		}

		/** From: where another player stands, relative to the prisoner; zero = through his own eyes */
		void Shoot(ACH_Prisoner* P, const TCHAR* Name, const FVector& From = FVector::ZeroVector, const FVector& To = FVector::ZeroVector)
		{
			if (!Eye)
			{
				return;
			}
			TInlineComponentArray<UPrimitiveComponent*> Parts(P);
			for (UPrimitiveComponent* C : Parts) // the capture belongs to nobody: show what only the owner sees, hide what the owner does not see
			{
				C->SetHiddenInSceneCapture(From.IsZero() && C->bOwnerNoSee);
				C->SetOnlyOwnerSee(false);
			}
			const UCameraComponent* View = P->FindComponentByClass<UCameraComponent>();
			Eye->SetWorldLocationAndRotation(View->GetComponentLocation(), View->GetComponentRotation());
			Eye->FOVAngle = From.IsZero() ? 90.f : 50.f;
			if (!From.IsZero())
			{
				Eye->SetWorldLocationAndRotation(P->GetActorLocation() + From, (To - From).Rotation());
			}
			for (UPrimitiveComponent* C : Parts)
			{
				TArray<UTexture*> Used;
				C->GetUsedTextures(Used, EMaterialQualityLevel::High);
				for (UTexture* T : Used)
				{
					if (UTexture2D* T2 = Cast<UTexture2D>(T)) { T2->SetForceMipLevelsToBeResident(600.f); }
				}
			}
			IStreamingManager::Get().StreamAllResources(10.f);
			for (int32 i = 0; i < 10; ++i)
			{
				Eye->CaptureScene();
				if (i < 2) // the first pictures only ask for the materials
				{
					FlushRenderingCommands();
					FAssetCompilingManager::Get().FinishAllCompilation();
					if (GShaderCompilingManager) { GShaderCompilingManager->FinishAllCompilation(); }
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

	/** Place in the picture at 90 degrees and 16:9: 1 = right / upper edge */
	FString OnScreen(const FVector& V)
	{
		return V.X > 1.0 ? FString::Printf(TEXT("(%.2f %.2f)"), V.Y / V.X, V.Z / V.X / 0.5625) : FString(TEXT("(behind)"));
	}
}

bool FRYHandsTest::RunTest(const FString& Parameters)
{
	using namespace RYHandsTestLocal;
	const TCHAR* ArmsPath = TEXT("/Game/Art/Characters/G50/SK_Koca_FPArms.SK_Koca_FPArms");
	USkeletalMesh* Body = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Art/Characters/G50/SK_Prisoner_G50_1.SK_Prisoner_G50_1"));
	USkeletalMesh* Arms = LoadObject<USkeletalMesh>(nullptr, ArmsPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	AddInfo(FString::Printf(TEXT("arm mesh: %s"), Arms ? TEXT("SK_Koca_FPArms") : TEXT("missing, the body stands in")));
	USkeletalMesh* Mesh = Arms ? Arms : Body;
	FRYHandRig Rig;
	if (!TestNotNull(TEXT("mesh"), Mesh) || !TestTrue(TEXT("all arm and finger bones"), Rig.Init(Mesh->GetRefSkeleton())))
	{
		return false;
	}

	// ---- 1. The axes the poses were written for
	for (int32 s = 0; s < 2; ++s)
	{
		const FRYHandRig::FSide& S = Rig.Sides[s];
		AddInfo(FString::Printf(TEXT("side %d: arm %s, elbow %s, wrist %s, middle finger %s, lengths %.1f + %.1f, wrist to finger %.1f"), s,
			*Rig.Ref[S.Arm].GetLocation().ToCompactString(), *Rig.Ref[S.ForeArm].GetLocation().ToCompactString(), *Rig.Ref[S.Hand].GetLocation().ToCompactString(),
			*Rig.Ref[S.Finger[2][0]].GetLocation().ToCompactString(), S.UpperLength, S.LowerLength,
			FVector::Dist(Rig.Ref[S.Hand].GetLocation(), Rig.Ref[S.Finger[2][0]].GetLocation())));
		TestTrue(TEXT("fingers point out to the side"), S.Fingers.X * (s == FRYHandRig::Left ? 1.0 : -1.0) > 0.9);
		TestTrue(TEXT("palm down"), S.Palm.Z < -0.9);
	}

	// ---- 2. Finger tips of two poses against the numbers of the modelling script
	double Worst = 0.0;
	for (const FKnownHand& K : Known)
	{
		FRYHandRig R = Rig;
		const FVector Wrist = R.Ref[R.Sides[K.Side].Hand].GetLocation();
		FQuat Turns[FRYHandRig::NumTurns];
		for (int32 f = 0; f < 5; ++f)
		{
			for (int32 i = 0; i < 4; ++i)
			{
				if (R.Sides[K.Side].Finger[f][i] == INDEX_NONE)
				{
					R.Sides[K.Side].Finger[f][i] = R.Ref.AddDefaulted();
				}
				R.Ref[R.Sides[K.Side].Finger[f][i]].SetLocation(Wrist + K.Joint[f][i]);
			}
		}
		for (int32 i = 0; i < FRYHandRig::NumTurns; ++i)
		{
			Turns[i] = FRYHandRig::PoseTurn(K.Side, K.Pose, i);
		}
		TArray<FTransform> Bones = R.Ref;
		R.PoseHand(K.Side, Turns, FQuat::Identity, Wrist, Bones);
		for (int32 f = 0; f < 5; ++f)
		{
			Worst = FMath::Max(Worst, FVector::Dist(Bones[R.Sides[K.Side].Finger[f][3]].GetLocation(), Wrist + K.Tip[f]));
		}
	}
	AddInfo(FString::Printf(TEXT("finger tips: worst difference %.4f cm"), Worst));
	TestTrue(TEXT("finger tips where the modelling script has them"), Worst < 0.05);

	// ---- 3. G-167: the arm behind a hand anywhere: the wrist stays where the hand is, the bones keep their lengths, the wrist bends no further than a wrist does
	FRandomStream Rand(55);
	double WorstReach = 0.0, WorstLength = 0.0, WorstBend = 0.0;
	bool bHealthy = true;
	TArray<FTransform> Bones = Rig.Ref;
	for (int32 n = 0; n < 4000; ++n)
	{
		const int32 s = n & 1;
		const FRYHandRig::FSide& S = Rig.Sides[s];
		const FVector Shoulder(Rand.FRandRange(-30.f, 30.f), Rand.FRandRange(-30.f, 30.f), Rand.FRandRange(-80.f, 0.f));
		const double Far = Rig.Reach(s) * Rand.FRandRange(0.0f, 2.5f);
		const FVector Wrist = n % 97 == 0 ? Shoulder : FVector(Shoulder + Rand.VRand() * Far);
		const FVector Pole = n % 53 == 0 ? (Wrist - Shoulder) : Rand.VRand();
		const FQuat Turn = FQuat(Rand.VRand(), Rand.FRandRange(-3.f, 3.f));
		const FVector Fingers = Turn.RotateVector(S.Fingers);
		const FRYHandRig::FArm Arm = Rig.LayArm(s, Wrist, Fingers, Shoulder, Pole);
		FQuat Turns[FRYHandRig::NumTurns];
		for (int32 i = 0; i < FRYHandRig::NumTurns; ++i)
		{
			Turns[i] = FRYHandRig::PoseTurn(s, ERYHandPose::Relaxed, i);
		}
		Rig.PoseArm(s, Arm, Wrist, Turn, Bones);
		Rig.PoseHand(s, Turns, Turn, Wrist, Bones);
		bHealthy &= Healthy(Bones) && !Arm.Elbow.ContainsNaN() && !Arm.Shoulder.ContainsNaN() && Arm.Longer >= 1.0 && Arm.Longer < 1.7;
		WorstReach = FMath::Max(WorstReach, FVector::Dist(Bones[S.Hand].GetLocation(), Wrist));
		WorstLength = FMath::Max3(WorstLength, FMath::Abs(FVector::Dist(Bones[S.Arm].GetLocation(), Bones[S.ForeArm].GetLocation()) - S.UpperLength * Arm.Longer),
			FMath::Abs(FVector::Dist(Bones[S.ForeArm].GetLocation(), Bones[S.Hand].GetLocation()) - S.LowerLength));
		WorstBend = FMath::Max(WorstBend, FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct((Wrist - Arm.Elbow).GetSafeNormal(), Fingers), -1.0, 1.0))));
	}
	AddInfo(FString::Printf(TEXT("arm: 4000 hands, worst miss %.4f cm, worst bone length error %.4f cm, wrist bent by %.1f degrees at most"), WorstReach, WorstLength, WorstBend));
	TestTrue(TEXT("no NaN in the arm"), bHealthy);
	TestTrue(TEXT("the wrist is where the hand is"), WorstReach < 0.01);
	TestTrue(TEXT("the bones keep their length"), WorstLength < 0.05);
	TestTrue(TEXT("no broken wrist"), WorstBend < 50.0);

	// ---- 4. The body's grip against the hand-tuned one of the old hand: about the same directions
	{
		const FRYHandRig::FSide& S = Rig.Sides[FRYHandRig::Right];
		FTransform Grip;
		AddInfo(FString::Printf(TEXT("body has the new hands: %s"), FRYHandRig::BodyGrip(Body, Grip) ? TEXT("yes") : TEXT("no")));
		const FTransform Old(FQuat(0.40571f, -0.35477f, -0.56961f, 0.62055f).GetNormalized(), FVector(-0.041553f, -0.105708f, -0.080088f), FVector(0.01f));
		FRYHandRig BodyRig;
		BodyRig.Init(Body->GetRefSkeleton());
		const FTransform Was = Old * BodyRig.Ref[BodyRig.Sides[FRYHandRig::Right].Hand];
		const FVector Axis = FRYHandRig::HoldAxis(FRYHandRig::Right, ERYHandPose::Grip);
		AddInfo(FString::Printf(TEXT("old grip in the body: at wrist + %s, towards the thumb %s, along the fingers %s, scale %.3f; new: at wrist + %s, thumb %s, fingers %s"),
			*(Was.GetLocation() - BodyRig.Ref[BodyRig.Sides[FRYHandRig::Right].Hand].GetLocation()).ToCompactString(), *Was.GetUnitAxis(EAxis::Z).ToCompactString(),
			*Was.GetUnitAxis(EAxis::X).ToCompactString(), Was.GetScale3D().X, *FRYHandRig::HoldCentre(FRYHandRig::Right, ERYHandPose::Grip).ToCompactString(),
			*Axis.ToCompactString(), *S.Fingers.ToCompactString()));
		TestTrue(TEXT("the thumb side is the same as before"), FVector::DotProduct(Was.GetUnitAxis(EAxis::Z), Axis) > 0.7);
	}

	// ---- 5. The whole thing on a prisoner: tools, empty hands, gestures
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYHandsTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ACH_Prisoner* P = World->SpawnActor<ACH_Prisoner>(ACH_Prisoner::StaticClass(), FVector(0.0, 0.0, 200.0), FRotator::ZeroRotator, Always);
	AController* Mind = World->SpawnActor<AAIController>(AAIController::StaticClass(), FTransform::Identity, Always);
	if (TestNotNull(TEXT("prisoner"), P) && TestNotNull(TEXT("controller"), Mind))
	{
		P->Controller = Mind; // no possession: only the view is needed
		URYFirstPersonHands* H = P->GetFirstPersonHands();
		TestEqual(TEXT("without the arm mesh the old arm stays"), H->IsUsable(), Arms != nullptr);
		H->SetHandMesh(Mesh);
		UCOMP_PrisonerTools* Tools = P->GetToolsComponent();
		const FQuat BodyFromEye(FVector::UpVector, -UE_HALF_PI);
		auto Bone = [&](int32 Index) { return BodyFromEye.RotateVector(H->GetBoneTransformByName(H->GetBoneName(Index), EBoneSpaces::ComponentSpace).GetLocation()); };
		auto Report = [&](const TCHAR* What)
		{
			FString Line(What);
			for (int32 s = 1; s >= 0; --s)
			{
				const FRYHandRig::FSide& S = H->Rig.Sides[s];
				Line += FString::Printf(TEXT(" | %s shoulder %s elbow %s wrist %s middle tip %s"), s ? TEXT("R") : TEXT("L"), *OnScreen(Bone(S.Arm)), *OnScreen(Bone(S.ForeArm)),
					*OnScreen(Bone(S.Hand)), *OnScreen(Bone(S.Finger[2][2])));
				const FVector Shoulder = Bone(S.Arm);
				TestTrue(TEXT("the shoulder stays below the view"), Shoulder.X <= 1.0 || Shoulder.Z / Shoulder.X < -0.5625);
			}
			AddInfo(Line);
			TestTrue(TEXT("no NaN in the hands"), Healthy(H->Bones));
			TestTrue(TEXT("the hands are shown"), H->IsVisible());
		};
		FCamera Camera;
		Camera.Open(World, P);
		const float Dt = 1.f / 60.f;
		auto Step = [&](int32 Frames)
		{
			for (int32 i = 0; i < Frames; ++i)
			{
				Tools->TickComponent(Dt, LEVELTICK_All, nullptr);
			}
		};

		const FVector Grip(0.0, 0.0, 20.0);
		const TCHAR* Names[3] = { TEXT("pickaxe"), TEXT("axe"), TEXT("rod") };
		TArray<UStaticMeshComponent*> Statics;
		P->GetComponents(Statics);
		UStaticMeshComponent* const* ToolMesh = Statics.FindByPredicate([](const UStaticMeshComponent* C) { return C->GetFName() == TEXT("EquippedToolMesh"); });
		for (int32 t = 0; t < 3; ++t)
		{
			Tools->Server_EquipToolSlot(t + 1);
			Step(90);
			Report(Names[t]);
			Camera.Shoot(P, Names[t]);
			auto Miss = [&]()
			{
				const FVector Fist = H->GetRelativeScale3D().X * (H->Hands[1].Pos + H->Hands[1].Turn.RotateVector(FRYHandRig::HoldCentre(1, H->Hands[1].Fingers)));
				const FVector Wrist = Bone(H->Rig.Sides[1].Hand) - H->Hands[1].Pos;
				return FMath::Max(FVector::Dist(Fist, (*ToolMesh)->GetRelativeTransform().TransformPosition(Grip)), Wrist.Size());
			};
			const double Still = Miss();
			double Swinging = 0.0;
			Tools->PlayTactileSwing();
			for (int32 i = 0; i < 40; ++i)
			{
				Step(1);
				Swinging = FMath::Max(Swinging, Miss());
				if (i == 10) { Report(TEXT("   in the swing")); }
				if (i == 10) { Camera.Shoot(P, *FString::Printf(TEXT("%s_swing"), Names[t])); }
			}
			AddInfo(FString::Printf(TEXT("%s: right fist off the handle by %.3f cm at rest, %.3f cm at most in a swing"), Names[t], Still, Swinging));
			TestTrue(TEXT("the fist holds the handle"), Still < 0.1 && Swinging < 0.1);
		}
		Tools->Server_EquipToolSlot(0);
		Step(90);
		Report(TEXT("empty, standing"));
		Camera.Shoot(P, TEXT("standing"));
		for (const float Speed : { 340.f, 640.f })
		{
			P->GetCharacterMovement()->Velocity = FVector(Speed, 0.0, 0.0);
			P->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
			double Highest = -10.0;
			for (int32 i = 0; i < 120; ++i)
			{
				Step(1);
				if (i == 100 || (i == 112 && Speed > 400.f)) { Camera.Shoot(P, *FString::Printf(TEXT("speed%.0f_%d"), Speed, i)); }
				for (int32 s = 0; s < 2; ++s)
				{
					const FVector Tip = Bone(H->Rig.Sides[s].Finger[2][2]);
					Highest = FMath::Max(Highest, Tip.Z / FMath::Max(1.0, Tip.X) / 0.5625);
				}
			}
			Report(Speed < 400.f ? TEXT("walking") : TEXT("running"));
			AddInfo(FString::Printf(TEXT("   highest finger at %.2f of the picture (-1 = lower edge)"), Highest));
		}
		P->GetCharacterMovement()->Velocity = FVector::ZeroVector;
		Step(60);
		const FVector Eye = P->GetPawnViewLocation();
		for (int32 g = 0; g < static_cast<int32>(ERYHandGesture::Throw); ++g)
		{
			const FVector Target = Eye + FVector(170.0, 12.0, -25.0);
			H->PlayGesture(static_cast<ERYHandGesture>(g), Target);
			int32 Frames = 0;
			double Closest = 1.e9;
			while (H->IsGesturing() && Frames < 120)
			{
				Step(1);
				++Frames;
				if (Frames == 9) { Report(*FString::Printf(TEXT("gesture %d"), g)); }
				if (Frames == 9 || Frames == 16) { Camera.Shoot(P, *FString::Printf(TEXT("gesture%d_%02d"), g, Frames)); }
				const FRYHandRig::FSide& S = H->Rig.Sides[1];
				const FVector Dir = FVector(170.0, 12.0, -25.0).GetSafeNormal();
				const FVector Tip = Bone(S.Finger[1][2]);
				Closest = FMath::Min(Closest, FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Tip.GetSafeNormal(), Dir), -1.0, 1.0))));
			}
			AddInfo(FString::Printf(TEXT("gesture %d: %.2f s, forefinger within %.1f degrees of the target"), g, Frames * Dt, Closest));
			TestTrue(TEXT("a gesture is short"), Frames * Dt <= 0.47f);
			TestTrue(TEXT("a gesture goes to the target"), Closest < 14.0);
			Step(30);
		}
		// A box and a ball between both hands
		for (const FVector& Half : { FVector(12.0, 12.0, 12.0), FVector(20.0, 45.0, 15.0) })
		{
			for (int32 i = 0; i < 60; ++i)
			{
				H->HoldBetweenHands(FTransform(FVector(49.0, 0.0, -21.0)), Half);
				Step(1);
			}
			Report(Half.Y < 20.0 ? TEXT("ball") : TEXT("wide box"));
			if (AStaticMeshActor* Held = Camera.Eye ? World->SpawnActor<AStaticMeshActor>(P->GetPawnViewLocation() + FVector(49.0, 0.0, -21.0), FRotator::ZeroRotator, Always) : nullptr)
			{
				Held->SetMobility(EComponentMobility::Movable);
				Held->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Half.Y < 20.0 ? TEXT("/Engine/BasicShapes/Sphere.Sphere") : TEXT("/Engine/BasicShapes/Cube.Cube")));
				Held->SetActorScale3D(Half / 50.0);
				Camera.Shoot(P, Half.Y < 20.0 ? TEXT("ball") : TEXT("box"));
				Held->Destroy();
			}
		}
		const double Start = FPlatformTime::Seconds();
		Step(1000);
		AddInfo(FString::Printf(TEXT("tools tick with hands: %.4f ms"), (FPlatformTime::Seconds() - Start)));
		// Somebody else's prisoner: nothing
		P->Controller = nullptr;
		Step(2);
		TestFalse(TEXT("no hands on other pawns"), H->IsVisible());
		// What the others see: the tool in the body's fist, and a pick-up
		if (Camera.Eye)
		{
			auto Pose = [P](const TCHAR* Clip, float Part)
			{
				UAnimSequence* A = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_%s"), Clip));
				P->GetMesh()->PlayAnimation(A, false);
				P->GetMesh()->SetPosition(A ? A->GetPlayLength() * Part : 0.f, false);
				P->GetMesh()->TickAnimation(0.f, false);
				P->GetMesh()->RefreshBoneTransforms();
			};
			P->GetMesh()->SetSkeletalMesh(Body); // the look comes with BeginPlay
			for (int32 m = 0; m < P->GetMesh()->GetNumMaterials(); ++m) { P->GetMesh()->SetMaterial(m, Body->GetMaterials()[m].MaterialInterface); }
			for (int32 t = 0; t < 3; ++t)
			{
				Tools->Server_EquipToolSlot(t + 1);
				Step(4);
				Pose(TEXT("Idle_Hold"), 0.4f);
				Camera.Shoot(P, *FString::Printf(TEXT("others_%s"), Names[t]), FVector(190.0, 170.0, 40.0), FVector(20.0, 5.0, 8.0));
			}
			Pose(TEXT("Dig"), 0.46f);
			Tools->Server_EquipToolSlot(1);
			Step(2);
			Camera.Shoot(P, TEXT("others_dig"), FVector(150.0, 230.0, 40.0), FVector(20.0, 0.0, -10.0));
		}
	}
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
