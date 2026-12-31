// G-100: the show on the club ship: money for the stage, the uncle who takes over and the dancer's return, the seats, the drinks.
//   UnrealEditor-Cmd.exe RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.ClubStage; Quit" -unattended -nullrhi
// With -RenderOffScreen -RYClubPictures=<folder> instead of -nullrhi it also writes pictures of what the players see. Changes nothing in the checks.
#include "CoreMinimal.h"
#include "Misc/AutomationTest.h"

#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS

#include "Activities/ClubStage.h"
#include "Activities/SlotMachine.h"
#include "Activities/ClubRing.h"
#include "Activities/ClubGlass.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "AssetCompilingManager.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "ContentStreaming.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYLookTypes.h"
#include "Engine/Engine.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/WorldSettings.h"
#include "ImageUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Stamina.h"
#include "ShaderCompiler.h"
#include "Player/COMP_Avatar.h"
#include "Components/PointLightComponent.h"
#include "Engine/PointLight.h"

namespace ClubStageTestLocal
{
	struct FPictures
	{
		FString Folder;
		USceneCaptureComponent2D* Eye = nullptr;
		UTextureRenderTarget2D* Target = nullptr;

		bool Open(UWorld* World)
		{
			if (!FParse::Value(FCommandLine::Get(), TEXT("RYClubPictures="), Folder) || !FApp::CanEverRender())
			{
				return false;
			}
			if (IConsoleVariable* Streaming = IConsoleManager::Get().FindConsoleVariable(TEXT("r.TextureStreaming")))
			{
				Streaming->Set(0);
			}
			Target = NewObject<UTextureRenderTarget2D>(World);
			Target->InitCustomFormat(1280, 720, PF_B8G8R8A8, false);
			Target->TargetGamma = 2.2f;
			Eye = World->SpawnActor<ASceneCapture2D>()->GetCaptureComponent2D();
			Eye->TextureTarget = Target;
			Eye->CaptureSource = SCS_FinalColorLDR;
			Eye->bCaptureEveryFrame = Eye->bCaptureOnMovement = false;
			Eye->bAlwaysPersistRenderingState = true;
			Eye->PostProcessSettings.bOverride_AutoExposureMethod = true;
			Eye->PostProcessSettings.AutoExposureMethod = AEM_Manual;
			Eye->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
			Eye->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
			Eye->PostProcessSettings.bOverride_AutoExposureBias = true;
			Eye->PostProcessSettings.AutoExposureBias = -1.f;
			FParse::Value(FCommandLine::Get(), TEXT("RYClubBias="), Eye->PostProcessSettings.AutoExposureBias);
			for (TActorIterator<AActor> It(World); It; ++It)
			{
				It->ForEachComponent<USkeletalMeshComponent>(false, [](USkeletalMeshComponent* C)
				{
					C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
					C->SetForcedLOD(1);
				});
			}
			return true;
		}

		/** Mine: through his own eyes; else from From to To, as another player sees him */
		void Shoot(const TCHAR* Name, ACH_Prisoner* Mine, const FVector& From = FVector::ZeroVector, const FVector& To = FVector::ZeroVector, float Fov = 90.f)
		{
			for (TActorIterator<ACH_Prisoner> It(Eye->GetWorld()); It; ++It)
			{
				It->ForEachComponent<UPrimitiveComponent>(false, [&](UPrimitiveComponent* C) // the capture belongs to nobody
				{
					C->SetHiddenInSceneCapture(*It == Mine ? C->bOwnerNoSee : C->bOnlyOwnerSee || C->ComponentHasTag(TEXT("OwnerOnly")));
					if (C->bOnlyOwnerSee)
					{
						C->ComponentTags.AddUnique(TEXT("OwnerOnly"));
						C->SetOnlyOwnerSee(false);
					}
				});
			}
			for (TActorIterator<AActor> It(Eye->GetWorld()); It; ++It)
			{
				It->ForEachComponent<UMeshComponent>(false, [](UMeshComponent* C)
				{
					TArray<UTexture*> Used;
					C->GetUsedTextures(Used, EMaterialQualityLevel::High);
					for (UTexture* T : Used)
					{
						if (UTexture2D* T2 = Cast<UTexture2D>(T)) { T2->SetForceMipLevelsToBeResident(600.f); }
					}
				});
			}
			IStreamingManager::Get().StreamAllResources(10.f);
			UCameraComponent* View = Mine ? Mine->FindComponentByClass<UCameraComponent>() : nullptr;
			if (View)
			{
				View->SetWorldRotation(Mine->GetControlRotation()); // no player's camera does it here
			}
			Eye->SetWorldLocationAndRotation(View ? View->GetComponentLocation() : From, View ? View->GetComponentRotation() : (To - From).Rotation());
			Eye->FOVAngle = Fov;
			for (int32 i = 0; i < 8; ++i)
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
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYClubStageTest, "RocketYard.ClubStage", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYClubStageTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYClubStageTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	FURL Url;
	Url.Port = 17894;
	Url.AddOption(TEXT("listen"));
	World->InitializeActorsForPlay(Url);
	TestTrue(TEXT("the world listens"), World->Listen(Url) && World->GetNetMode() == NM_ListenServer);
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay(); // there is no game mode to do it
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 60.f)
		{
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 60.f);
		}
	};
	auto Close = [World]()
	{
		World->EndPlay(EEndPlayReason::Quit);
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
		return true;
	};

	// The ship as it lies on the map, and its trader, who brings it in
	const FTransform Berth(FRotator::ZeroRotator, FVector(22050.f, -15600.f, -120.f));
	for (const TCHAR* Path : { TEXT("/Game/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Hull.SM_Boat_StripClub_Hull"), TEXT("/Game/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Interior.SM_Boat_StripClub_Interior") })
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Path);
		if (!TestNotNull(Path, Mesh))
		{
			return Close();
		}
		AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), Berth, Always);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(Mesh);
		A->SetActorTransform(Berth);
		A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
	}
	APirateBoatBase* Boat = World->SpawnActor<APirateBoatBase>(APirateBoatBase::StaticClass(), FTransform::Identity, Always);
	Boat->AssignBoat(1);
	Boat->Voyage->ArriveSeconds = 0.5f;
	Boat->Voyage->LeaveSeconds = 0.5f;
	Boat->Voyage->BobHeight = 0.f;
	TestEqual(TEXT("it is the dancer's boat"), Boat->GetBoatId(), AClubStage::BoatId);
	AClubStage* Stage = AClubStage::SpawnFor(Boat);
	if (!TestTrue(TEXT("the ship has a stage"), Stage && Stage->HasShip()))
	{
		return Close();
	}
	TestTrue(TEXT("one stage per match"), AClubStage::SpawnFor(Boat) == Stage && AClubStage::Get(World) == Stage);
	Stage->PatienceSeconds = 6.f;
	Stage->ReturnCost = 30;
	Stage->LeaveSeconds = FVector2D(0.4, 0.4);
	Stage->EmptySeconds = 0.4f;
	Stage->WalkSpeed = FVector2D(900.0, 900.0);
	const FRYShipFitRow& Fit = *Stage->Fit;
	AddInfo(FString::Printf(TEXT("%d seats, %d drinks, way behind the curtain %.0f cm"), Fit.Seats.Num(), Fit.DrinkKinds.Num(), Stage->WayLength));
	TestTrue(TEXT("there are seats, all of them usable"), Fit.Seats.Num() > 0 && Fit.Seats.Num() <= AClubStage::MaxSeats);
	TestTrue(TEXT("there are drinks"), Fit.DrinkKinds.Num() > 0 && Fit.DrinkKinds.Num() == Fit.DrinkPlaces.Num() && Fit.DrinkKinds.Num() <= AClubStage::MaxDrinks);

	APC_PrisonerController* PC[2] = {};
	ACH_Prisoner* P[2] = {};
	const FVector Pier(22050.f, -9000.f, 300.f);
	{
		AStaticMeshActor* Ground = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), FTransform(FRotator::ZeroRotator, Pier - FVector(0.f, 0.f, 150.f), FVector(12.f, 12.f, 1.f)), Always);
		Ground->SetMobility(EComponentMobility::Movable);
		Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
		Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
	}
	for (int32 i = 0; i < 2; ++i)
	{
		PC[i] = World->SpawnActor<APC_PrisonerController>(APC_PrisonerController::StaticClass(), FTransform::Identity, Always);
		P[i] = World->SpawnActor<ACH_Prisoner>(ACH_Prisoner::StaticClass(), FTransform(Pier + FVector(i * 120.f, 0.f, 0.f)), Always);
		if (!TestTrue(TEXT("prisoner and controller"), PC[i] && P[i]))
		{
			return Close();
		}
		PC[i]->Possess(P[i]);
	}
	Boat->SetPresentTonight(true);
	Wait(1.f);
	if (!TestTrue(TEXT("it is moored and open"), Stage->IsOpen()))
	{
		return Close();
	}

	auto Coins = [&](int32 i) { return P[i]->GetStashComponent()->PersonalBlackMarketCoins; };
	auto SetCoins = [&](int32 i, int32 To) { P[i]->GetStashComponent()->PersonalBlackMarketCoins = To; };
	auto World_ = [&](const FVector& OnHull) { return Stage->GetActorTransform().TransformPosition(OnHull); };
	auto StandAt = [&](int32 i, const FVector& Feet) { P[i]->TeleportTo(Feet + FVector(0.f, 0.f, P[i]->GetDefaultHalfHeight() + 4.f), FRotator::ZeroRotator, false, true); Wait(0.1f); };
	auto LookAt = [&](int32 i, const FVector& At)
	{
		FVector Eye, End;
		P[i]->GetInteractionTrace(Eye, End);
		PC[i]->SetControlRotation((At - Eye).Rotation());
	};
	auto InFrontOf = [&](int32 Seat, float Far) { return World_(Fit.Seats[Seat].At + FRotator(0.f, Fit.Seats[Seat].Yaw, 0.f).Vector() * Far); };
	auto Chest = [&]() { return Stage->GetPerformerLocation() + FVector(0.f, 0.f, 110.f); };
	auto Everyone = [&](const FVector& Feet) { StandAt(0, Feet); StandAt(1, Feet + FVector(120.f, 0.f, 0.f)); };

	// ---- seats: every one of them
	int32 Front = INDEX_NONE; // the sofa that sees the stage from nearest
	int32 Bar = INDEX_NONE;
	for (int32 s = 0; s < Fit.Seats.Num(); ++s)
	{
		const FRYShipSeat& Seat = Fit.Seats[s];
		const FString Name = FString::Printf(TEXT("seat %d (%s)"), s, *Seat.At.ToCompactString());
		for (int32 i = 0; i < 2; ++i) { P[i]->TeleportTo(World_(Seat.At) + FVector(0.f, 0.f, 95.f), FRotator::ZeroRotator, false, true); }
		Stage->SitDown(P[0], s);
		TestTrue(Name + TEXT(": the first one sits"), P[0]->GetSeat() == Stage->SeatBoxes[s] && AClubStage::SatOn(P[0]) == Stage);
		Stage->SitDown(P[1], s);
		TestTrue(Name + TEXT(": the second one does not"), !P[1]->IsSeated());
		P[1]->TeleportTo(Pier, FRotator::ZeroRotator, false, true);
		Wait(0.05f);
		if (!Seat.bBarStool && FMath::Abs(Seat.At.Z - (Stage->Podium.Z - 30.0)) < 80.0 && Stage->SeesStage(P[0])
			&& (Front == INDEX_NONE || FVector::Dist(Seat.At, Stage->Podium) < FVector::Dist(Fit.Seats[Front].At, Stage->Podium)))
		{
			Front = s;
		}
		if (Seat.bBarStool && (Bar == INDEX_NONE || FVector::Dist(Seat.At, FVector(Fit.DrinkPlaces[0])) < FVector::Dist(Fit.Seats[Bar].At, FVector(Fit.DrinkPlaces[0]))))
		{
			Bar = s;
		}
		Stage->StandUp(P[0]);
		const FVector Feet = P[0]->GetActorLocation() - FVector(0.f, 0.f, P[0]->GetDefaultHalfHeight());
		const FVector Off = Stage->GetActorTransform().InverseTransformPosition(Feet) - Seat.At;
		if (!TestTrue(Name + TEXT(": he gets up onto the floor beside it"), !P[0]->IsSeated() && FMath::Abs(Off.Z) < 40.0 && Off.Size2D() > 30.0 && Off.Size2D() < 180.0))
		{
			AddInfo(FString::Printf(TEXT("%s: stands %s from it"), *Name, *Off.ToCompactString()));
		}
	}
	if (!TestTrue(TEXT("a sofa by the stage and a stool at the bar"), Front != INDEX_NONE && Bar != INDEX_NONE))
	{
		return Close();
	}

	// ---- the keys as the players use them
	StandAt(0, InFrontOf(Front, 85.f));
	LookAt(0, World_(Fit.Seats[Front].At + FVector(0.f, 0.f, 45.f)));
	TestTrue(TEXT("he looks at the sofa"), Stage->FindLook(P[0]).What == AClubStage::ELook::Seat);
	float Bars = 0.f;
	TestTrue(TEXT("the sofa says how to sit down"), AClubStage::HandsPrompt(P[0], Bars).ToString().Contains(TEXT("Otur")));
	IInteractableInterface::Execute_Interact(Stage, PC[0]);
	TestTrue(TEXT("the use key sits him down"), P[0]->IsSeated());
	P[0]->GetInteractionComponent()->Server_LeaveDormSeat_Implementation();
	TestTrue(TEXT("the jump key gets him up"), !P[0]->IsSeated());
	Stage->SitDown(P[0], Front);
	TestTrue(TEXT("not from far away"), P[0]->IsSeated());

	// ---- money, thrown from the sofa
	SetCoins(0, 25);
	Wait(1.f);
	LookAt(0, Chest());
	TestTrue(TEXT("from the sofa he looks at the dancer"), Stage->FindLook(P[0]).What == AClubStage::ELook::Performer);
	TestTrue(TEXT("he is told how to throw"), AClubStage::HandsPrompt(P[0], Bars).ToString().Contains(TEXT("Para At")));
	Stage->ServerToss(P[0]);
	TestEqual(TEXT("one throw costs its coins"), Coins(0), 25 - Stage->TossCost);
	TestEqual(TEXT("its notes lie on the stage"), Stage->BillsThrown, Stage->BillsPerToss);
	Stage->ServerToss(P[0]);
	TestEqual(TEXT("too fast: nothing"), Coins(0), 25 - Stage->TossCost);
	Wait(0.6f);
	Stage->ServerToss(P[0]);
	TestEqual(TEXT("the second throw"), Coins(0), 25 - 2 * Stage->TossCost);
	Wait(0.6f);
	Stage->ServerToss(P[0]);
	TestEqual(TEXT("not enough money: nothing"), Coins(0), 25 - 2 * Stage->TossCost);
	TestEqual(TEXT("and no notes"), Stage->BillsThrown, 2 * Stage->BillsPerToss);
	SetCoins(1, 100);
	StandAt(1, Pier);
	Stage->ServerToss(P[1]);
	TestEqual(TEXT("from the pier: nothing"), Coins(1), 100);
	P[1]->TeleportTo(World_(Stage->Podium + FVector(0.f, 0.f, 420.f)), FRotator::ZeroRotator, false, true);
	const bool bSeesFromAbove = Stage->SeesStage(P[1]);
	Stage->ServerToss(P[1]);
	TestEqual(TEXT("through the ceiling: nothing"), Coins(1), 100);
	AddInfo(FString::Printf(TEXT("from the deck above he %s the stage"), bSeesFromAbove ? TEXT("sees") : TEXT("does not see")));
	StandAt(1, Pier + FVector(120.f, 0.f, 0.f));

	// ---- nobody aboard: she waits for as long as it takes
	Stage->StandUp(P[0]);
	StandAt(0, Pier);
	const float Before = Stage->Unpaid;
	Wait(Stage->PatienceSeconds + 1.f);
	TestTrue(TEXT("with nobody aboard her patience stands still"), Stage->Act.Who == EClubPerformer::Dancer && Stage->Unpaid - Before < 0.6f);

	// ---- nobody pays
	Stage->SitDown(P[0], Front);
	TestTrue(TEXT("a seat does not reach the pier"), !P[0]->IsSeated());
	StandAt(0, InFrontOf(Front, 85.f));
	Stage->SitDown(P[0], Front);
	SetCoins(0, 200);
	Stage->Unpaid = 0.f;
	Wait(Stage->PatienceSeconds * Stage->BoredAfter + 0.6f);
	TestTrue(TEXT("first she is bored"), Stage->Act.bBored && Stage->Act.Who == EClubPerformer::Dancer);
	Stage->ServerToss(P[0]);
	TestTrue(TEXT("money cheers her up again"), !Stage->Act.bBored && Stage->Unpaid == 0.f && Coins(0) == 200 - Stage->TossCost);
	for (int32 i = 0; i < 100 && Stage->Act.Who == EClubPerformer::Dancer; ++i)
	{
		Wait(0.1f);
	}
	TestTrue(TEXT("then she has had enough and the uncle comes"), Stage->Act.Who == EClubPerformer::Dayi && Stage->Act.bChange);
	TestEqual(TEXT("the money goes with her"), Stage->BillsThrown, 0);
	TSet<int32> Steps;
	bool bHerFirst = true;
	const int32 Paid = Coins(0);
	for (int32 i = 0; i < 100 && Stage->GetMoment().Step != FClubMoment::EStep::Dancing; ++i)
	{
		const FClubMoment M = Stage->GetMoment();
		Steps.Add(static_cast<int32>(M.Step));
		bHerFirst &= M.Who == (M.Step < FClubMoment::EStep::Empty ? EClubPerformer::Dancer : EClubPerformer::Dayi);
		Stage->ServerToss(P[0]);
		Wait(0.1f);
	}
	TestTrue(TEXT("she leaves, the stage is empty, he walks on"), Steps.Num() == 4 && bHerFirst);
	TestTrue(TEXT("he dances"), Stage->GetMoment().Step == FClubMoment::EStep::Dancing && Stage->GetMoment().Who == EClubPerformer::Dayi);
	TestTrue(TEXT("he dances in the middle of the podium"), FVector::Dist(Stage->GetPerformerLocation(), World_(Stage->Podium)) < 5.0);
	TestEqual(TEXT("nothing can be thrown at an empty stage"), Coins(0), Paid);
	Wait(Stage->PatienceSeconds + 1.f);
	TestTrue(TEXT("he stays for as long as nobody pays"), Stage->Act.Who == EClubPerformer::Dayi);

	// ---- paid to go
	StandAt(1, InFrontOf(Front, 85.f));
	SetCoins(1, 100);
	Stage->ServerToss(P[0]);
	Stage->ServerToss(P[1]);
	TestEqual(TEXT("everybody's money counts together"), Stage->GetPaidForReturn(), 2 * Stage->TossCost);
	LookAt(0, Chest());
	Bars = 0.f;
	const FString Line = AClubStage::HandsPrompt(P[0], Bars).ToString();
	TestTrue(TEXT("he is told how much is missing"), Line.Contains(TEXT("20/30")) && FMath::IsNearlyEqual(Bars, 2.f / 3.f, 0.02f));
	TestTrue(TEXT("still him"), Stage->Act.Who == EClubPerformer::Dayi);
	Wait(0.6f);
	Stage->ServerToss(P[0]);
	TestTrue(TEXT("paid: he goes and she comes back"), Stage->Act.Who == EClubPerformer::Dancer && Stage->Act.bChange && Stage->GetPaidForReturn() == 0);
	Wait(3.f);
	TestTrue(TEXT("she dances again"), Stage->GetMoment().Step == FClubMoment::EStep::Dancing && Stage->GetMoment().Who == EClubPerformer::Dancer);
	Stage->StandUp(P[0]);

	// ---- the bar
	for (int32 k = 0; k < Fit.DrinkKinds.Num(); ++k)
	{
		const FRYClubDrinkRow* Drink = Stage->DrinkRow(k);
		const FString Name = Fit.DrinkKinds[k].ToString();
		if (!TestTrue(Name + TEXT(" is in the table and has a model"), Drink && Drink->Mesh))
		{
			continue;
		}
		// He stands where he can reach the glass
		const FVector Glass = World_(FVector(Fit.DrinkPlaces[k]) + FVector(0.f, 0.f, 8.f));
		const FVector StoolFeet = World_(Fit.Seats[Bar].At);
		const FVector Side = (StoolFeet - FVector(Glass.X, Glass.Y, StoolFeet.Z)).GetSafeNormal2D();
		StandAt(0, FVector(Glass.X, Glass.Y, StoolFeet.Z) + FVector(FMath::Abs(Side.X) > 0.01 ? FMath::Sign(Side.X) * 105.0 : 0.0, 0.0, 4.0));
		LookAt(0, Glass);
		const AClubStage::FLook Look = Stage->FindLook(P[0]);
		TestTrue(Name + TEXT(": it can be looked at"), Look.What == AClubStage::ELook::Drink && Look.Index == k);
		SetCoins(0, 50);
		P[0]->GetStaminaComponent()->DrainStamina(80.f);
		const float Tired = P[0]->GetStaminaComponent()->GetCurrentStamina();
		Stage->ServerBuy(P[0], k);
		const FClubDrink* Mine = AClubStage::DrinkOf(P[0]);
		TestTrue(Name + TEXT(": bought, it is in his hand"), Mine && Mine->Kind == k && Mine->SipsLeft == Drink->Sips);
		TestEqual(Name + TEXT(": paid"), Coins(0), 50 - Drink->Price);
		Wait(0.6f);
		Stage->ServerBuy(P[0], k);
		TestEqual(Name + TEXT(": one at a time"), Coins(0), 50 - Drink->Price);
		Wait(0.6f);
		if (k == 0)
		{
			Stage->ServerSip(P[0]);
			Stage->ServerSip(P[0]);
			TestEqual(TEXT("a sip takes its time"), static_cast<int32>(AClubStage::DrinkOf(P[0])->SipsLeft), Drink->Sips - 1);
			TestTrue(TEXT("it gives energy"), P[0]->GetStaminaComponent()->GetCurrentStamina() >= Tired + Drink->EnergyPerSip * 0.99f);
			StandAt(0, InFrontOf(Front, 85.f));
			Stage->SitDown(P[0], Front);
			TestTrue(TEXT("he sits down with it"), P[0]->IsSeated() && AClubStage::DrinkOf(P[0]));
			for (int32 Sip = 1; Sip < Drink->Sips; ++Sip)
			{
				Wait(Stage->SipSeconds);
				Stage->ServerSip(P[0]);
			}
			Wait(0.2f);
			TestTrue(TEXT("the last sip is still in his hand"), AClubStage::DrinkOf(P[0]) && AClubStage::DrinkOf(P[0])->SipsLeft == 0);
			Wait(Stage->SipSeconds + 0.3f);
			TestTrue(TEXT("empty: he puts it down by himself"), !AClubStage::DrinkOf(P[0]));
			Stage->StandUp(P[0]);
		}
		else
		{
			Stage->ServerPutDown(P[0]);
			TestTrue(Name + TEXT(": put down"), !AClubStage::DrinkOf(P[0]));
		}
	}
	StandAt(0, InFrontOf(Bar, -110.f));
	SetCoins(0, 0);
	Wait(0.6f);
	Stage->ServerBuy(P[0], 0);
	TestTrue(TEXT("no money, no drink"), !AClubStage::DrinkOf(P[0]));
	SetCoins(1, 100);
	StandAt(1, InFrontOf(Front, 85.f));
	Wait(0.6f);
	Stage->ServerBuy(P[1], 0);
	TestTrue(TEXT("not from across the room"), !AClubStage::DrinkOf(P[1]) && Coins(1) == 100);
	Stage->ServerBuy(P[1], 200);
	TestTrue(TEXT("nor one that does not exist"), !AClubStage::DrinkOf(P[1]) && Coins(1) == 100);

	// ---- G-103: the drop key with a glass in the hand
	auto Glasses = [World](AClubGlass*& OutOne) { int32 Num = 0; for (TActorIterator<AClubGlass> It(World); It; ++It) { OutOne = *It; ++Num; } return Num; };
	AClubGlass* Stands = nullptr;
	{
		const FVector Counter = World_(FVector(Fit.DrinkPlaces[1]) + FVector(0.f, 0.f, 8.f));
		const FVector StoolFeet = World_(Fit.Seats[Bar].At);
		const float Side = StoolFeet.X < Counter.X ? -1.f : 1.f;
		StandAt(0, FVector(Counter.X, Counter.Y, StoolFeet.Z) + FVector(Side * 105.0, 0.0, 4.0));
		SetCoins(0, 50);
		Wait(0.6f);
		Stage->ServerBuy(P[0], 1);
		Wait(0.6f);
		Stage->ServerSip(P[0]);
		const int32 Full = AClubStage::DrinkOf(P[0]) ? AClubStage::DrinkOf(P[0])->SipsLeft : 0;
		// Nobody's own moves in this world: the server is told that they walk
		auto WalkTo = [&](int32 i, const FVector& Feet) { StandAt(i, Feet); P[i]->GetCharacterMovement()->SetMovementMode(MOVE_Walking); Wait(0.1f); };
		StandAt(1, Pier);
		WalkTo(0, InFrontOf(Front, 85.f));
		AddInfo(FString::Printf(TEXT("the hall's floor is %.0f above the sea"), InFrontOf(Front, 85.f).Z - 65.f));
		TestEqual(TEXT("the hint for a glass"), P[0]->GetCarryComponent()->GetDropHint(false), FString(TEXT("[Q] Yere At")));
		P[0]->GetCarryComponent()->HandleDropKey();
		P[0]->GetCarryComponent()->HandleDropKey();
		TestTrue(TEXT("the glass is out of his hand and stands there once"), Full > 0 && !AClubStage::DrinkOf(P[0]) && Glasses(Stands) == 1);
		if (Stands)
		{
			const FVector Off = Stands->GetActorLocation() - (P[0]->GetActorLocation() - FVector(0.f, 0.f, P[0]->GetDefaultHalfHeight()));
			AddInfo(FString::Printf(TEXT("the glass stands %.0f from his feet, %.0f higher"), Off.Size2D(), Off.Z));
			TestTrue(TEXT("on the floor before him, as full as it was"), Off.Size2D() < 80.0 && FMath::Abs(Off.Z) < 12.0 && Stands->SipsLeft == Full && Stands->Kind == 1);
			TestTrue(TEXT("it goes with the ship"), Stands->GetAttachParentActor() == Stage);
			TestTrue(TEXT("it says how to take it"), IInteractableInterface::Execute_GetInteractPrompt(Stands).ToString().StartsWith(TEXT("[E] ")));
			StandAt(1, Pier);
			IInteractableInterface::Execute_Interact(Stands, PC[1]);
			TestTrue(TEXT("nobody takes it from the pier"), !AClubStage::DrinkOf(P[1]) && Glasses(Stands) == 1);
			StandAt(0, Pier);
			WalkTo(1, InFrontOf(Front, 85.f));
			Wait(0.6f);
			LookAt(1, Stands->GetActorLocation() + FVector(0.f, 0.f, 8.f));
			P[1]->GetInteractionComponent()->Server_TryInteract(false);
			Wait(0.1f);
			TestTrue(TEXT("the other one takes it with [E], and it is not refilled"), AClubStage::DrinkOf(P[1]) && AClubStage::DrinkOf(P[1])->SipsLeft == Full && AClubStage::DrinkOf(P[1])->Kind == 1);
			TestEqual(TEXT("it stands nowhere then"), Glasses(Stands), 0);
			P[1]->GetCarryComponent()->HandleDropKey();
			TestEqual(TEXT("he lets go of it too"), Glasses(Stands), 1);
		}
		StandAt(0, Pier);
	}

	ClubStageTestLocal::FPictures Pictures;
	if (Pictures.Open(World))
	{
		for (int32 i = 0; i < 2; ++i)
		{
			*ACH_Prisoner::StaticClass()->FindPropertyByName(TEXT("LookIndex"))->ContainerPtrToValuePtr<int32>(P[i]) = i;
			P[i]->ProcessEvent(P[i]->FindFunctionChecked(TEXT("OnRep_LookIndex")), nullptr);
		}
		PC[0]->SetAsLocalPlayerController(); // the hands and the glass in front of his own eyes
		const AClubStage* Usual = GetDefault<AClubStage>();
		Stage->PatienceSeconds = Usual->PatienceSeconds;
		Stage->LeaveSeconds = Usual->LeaveSeconds;
		Stage->EmptySeconds = Usual->EmptySeconds;
		Stage->WalkSpeed = Usual->WalkSpeed;
		Stage->StartAct(EClubPerformer::Dancer, false);
		SetCoins(0, 500);
		StandAt(1, Pier);
		StandAt(0, InFrontOf(Front, 85.f));
		Stage->SitDown(P[0], Front);
		Wait(1.f);
		LookAt(0, Chest());
		Wait(0.2f);
		Pictures.Shoot(TEXT("own_sofa"), P[0]);
		AClubStage::HandleUseKey(P[0]);
		for (int32 i = 0; i < 6; ++i)
		{
			Wait(i == 5 ? 1.f : i ? 0.14f : 0.1f);
			Pictures.Shoot(*FString::Printf(TEXT("own_toss_%d"), i), P[0]);
		}
		Wait(1.f);
		P[0]->ToggleCameraPerspective();
		const FVector Sofa = World_(Fit.Seats[Front].At);
		const FVector Beside = InFrontOf(Front, 150.f) + (Sofa - World_(Stage->Podium)).GetSafeNormal2D().RotateAngleAxis(90.0, FVector::UpVector) * 170.0 + FVector(0.0, 0.0, 150.0);
		AClubStage::HandleUseKey(P[0]);
		for (int32 i = 0; i < 4; ++i)
		{
			Wait(i ? 0.2f : 0.12f);
			Pictures.Shoot(*FString::Printf(TEXT("others_toss_%d"), i), nullptr, Beside, Sofa + FVector(0.0, 0.0, 95.0), 75.f);
		}
		P[0]->ToggleCameraPerspective();
		Wait(1.f);
		Stage->Unpaid = Stage->PatienceSeconds + 1.f;
		const FVector Hall = World_(Stage->Podium + FVector(-330.f, 150.f, 140.f));
		for (int32 i = 0; i < 9; ++i)
		{
			Wait(1.2f);
			Pictures.Shoot(*FString::Printf(TEXT("change_%d"), i), nullptr, Hall, World_(Stage->Podium + FVector(60.f, -40.f, 70.f)), 80.f);
		}
		Stage->StandUp(P[0]);
		for (int32 k = 0; k < Fit.DrinkKinds.Num(); ++k)
		{
			const FVector Glass = World_(FVector(Fit.DrinkPlaces[k]) + FVector(0.f, 0.f, 8.f));
			const FString Name = Fit.DrinkKinds[k].ToString();
			StandAt(0, FVector(Glass.X, Glass.Y, World_(Fit.Seats[Bar].At).Z) + FVector(FMath::Sign(World_(Fit.Seats[Bar].At).X - Glass.X) * 100.0, 0.0, 4.0));
			LookAt(0, Glass);
			Wait(0.3f);
			Pictures.Shoot(*(TEXT("bar_") + Name), P[0]);
			Stage->ServerBuy(P[0], k);
			LookAt(0, Chest());
			Wait(1.f);
			for (int32 Others = 0; Others < 2; ++Others)
			{
				const FVector Head = P[0]->GetActorLocation() + FVector(0.0, 0.0, 35.0);
				const FVector From = Head + (Chest() - Head).GetSafeNormal2D().RotateAngleAxis(25.0, FVector::UpVector) * 190.0;
				const TCHAR* Who = Others ? TEXT("others") : TEXT("own");
				Pictures.Shoot(*FString::Printf(TEXT("%s_hold_%s"), Who, *Name), Others ? nullptr : P[0], From, Head - FVector(0.0, 0.0, 20.0), Others ? 60.f : 90.f);
				Stage->ServerSip(P[0]);
				Wait(Stage->SipSeconds * 0.48f);
				Pictures.Shoot(*FString::Printf(TEXT("%s_sip_%s"), Who, *Name), Others ? nullptr : P[0], From, Head - FVector(0.0, 0.0, 20.0), Others ? 60.f : 90.f);
				Wait(Stage->SipSeconds);
				P[0]->ToggleCameraPerspective();
				Wait(0.5f);
			}
			Stage->ServerPutDown(P[0]);
			Wait(0.6f);
		}
	}

	// ---- the ship leaves
	StandAt(0, InFrontOf(Bar, -110.f));
	SetCoins(0, 50);
	Wait(0.6f);
	Stage->ServerBuy(P[0], 0);
	TestTrue(TEXT("one for the way"), AClubStage::DrinkOf(P[0]) != nullptr);
	Boat->SetPresentTonight(false);
	Wait(1.5f);
	TestTrue(TEXT("the glasses stay on the ship"), !AClubStage::DrinkOf(P[0]) && !Stage->IsOpen());
	SetCoins(0, 50);
	Stage->ServerToss(P[0]);
	TestEqual(TEXT("no show, no money"), Coins(0), 50);
	return Close();
}

// G-363: the podium as a ring: gloves, two players, the bowl, falling and getting up, then Dayi. Pictures as above.
//   -ExecCmds="Automation RunTests RocketYard.ClubRing; Quit"
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYClubRingTest, "RocketYard.ClubRing", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYClubRingTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYClubRingTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	FURL Url;
	Url.Port = 17895;
	Url.AddOption(TEXT("listen"));
	World->InitializeActorsForPlay(Url);
	World->Listen(Url);
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay();
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 60.f)
		{
			++GFrameCounter;
			World->Tick(LEVELTICK_All, 1.f / 60.f);
		}
	};
	auto Close = [World]()
	{
		World->EndPlay(EEndPlayReason::Quit);
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
		return true;
	};
	const FTransform Berth(FRotator::ZeroRotator, FVector(22050.f, -15600.f, -120.f));
	for (const TCHAR* Path : { TEXT("/Game/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Hull.SM_Boat_StripClub_Hull"), TEXT("/Game/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Interior.SM_Boat_StripClub_Interior") })
	{
		AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), Berth, Always);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
		A->SetActorTransform(Berth);
		A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
	}
	APirateBoatBase* Boat = World->SpawnActor<APirateBoatBase>(APirateBoatBase::StaticClass(), FTransform::Identity, Always);
	Boat->AssignBoat(1);
	Boat->Voyage->ArriveSeconds = Boat->Voyage->LeaveSeconds = 0.5f;
	Boat->Voyage->BobHeight = 0.f;
	AClubStage* Stage = AClubStage::SpawnFor(Boat);
	AClubRing* Ring = AClubRing::Get(World);
	if (!TestTrue(TEXT("the stage has a ring"), Stage && Stage->HasShip() && Ring && Ring->bAboard))
	{
		return Close();
	}
	APC_PrisonerController* PC[3] = {};
	ACH_Prisoner* P[3] = {};
	for (int32 i = 0; i < 3; ++i)
	{
		PC[i] = World->SpawnActor<APC_PrisonerController>(APC_PrisonerController::StaticClass(), FTransform::Identity, Always);
		P[i] = World->SpawnActor<ACH_Prisoner>(ACH_Prisoner::StaticClass(), FTransform(FVector(22050.f + i * 100.f, -9000.f, 300.f)), Always);
		if (i < 2) { PC[i]->SetAsLocalPlayerController(); } // they move by themselves here
		PC[i]->Possess(P[i]);
	}
	Boat->SetPresentTonight(true);
	Wait(1.f);
	ClubStageTestLocal::FPictures Pictures;
	const bool bPictures = Pictures.Open(World);
	const auto OnShip = [&](const FVector& At) { return Stage->GetActorTransform().TransformPosition(Stage->Podium + At); };
	const auto Put = [&](int32 i, float Yaw, float Far)
	{
		P[i]->TeleportTo(OnShip(FRotator(0.f, Yaw, 0.f).Vector() * Far + FVector(0.f, 0.f, -30.f)) + FVector(0.f, 0.f, P[i]->GetDefaultHalfHeight() + 4.f), FRotator::ZeroRotator, false, true);
		Wait(0.2f);
	};
	const auto LookAt = [&](int32 i, const FVector& At)
	{
		FVector Eye, End;
		P[i]->GetInteractionTrace(Eye, End);
		PC[i]->SetControlRotation((At - Eye).Rotation());
	};
	const auto Overview = [&](const TCHAR* Name) { if (bPictures) { for (int32 i = 0; i < 2; ++i) { if (!P[i]->IsThirdPerson()) { P[i]->ToggleCameraPerspective(); } } Wait(0.05f); Pictures.Shoot(Name, nullptr, OnShip(FVector(20.f, 320.f, 185.f)), OnShip(FVector(0.f, 0.f, 70.f)), 80.f); } };
	double PunchAge = 10.0;
	const auto Own = [&](const TCHAR* Name, int32 i) { if (bPictures) { if (P[i]->IsThirdPerson()) { P[i]->ToggleCameraPerspective(); } Wait(0.6f); Ring->PunchAt[0] = World->GetTimeSeconds() - PunchAge; P[i]->FindComponentByClass<UCameraComponent>()->SetWorldRotation(P[i]->GetControlRotation()); Wait(0.03f); Pictures.Shoot(Name, P[i]); } };
	const auto Use = [&](int32 i) { Wait(0.6f); IInteractableInterface::Execute_Interact(Ring, PC[i]); };
	const auto PhaseIs = [&](ERYRingPhase Phase) { return Ring->Match.Phase == Phase; };
	const auto Until = [&](ERYRingPhase Phase, float Most) { for (float t = 0.f; t < Most && !PhaseIs(Phase); t += 0.1f) { Wait(0.1f); } return PhaseIs(Phase); };

	Put(0, 66.f, 262.f);
	Put(1, 45.f, 270.f);
	Put(2, 0.f, 330.f);
	for (int32 i = 0; i < 3; ++i) { P[i]->GetStashComponent()->PersonalBlackMarketCoins = 100; }
	LookAt(0, Ring->StandBox->GetComponentLocation());
	{
		FVector Eye, End;
		P[0]->GetInteractionTrace(Eye, End);
		FHitResult Hit;
		FCollisionQueryParams Params(NAME_None, false, P[0]);
		World->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Params);
		TestTrue(TEXT("he looks at the stand"), Hit.GetActor() == Ring);
	}
	Own(TEXT("ring_01_stand"), 0);
	Use(0);
	TestTrue(TEXT("the first one waits"), PhaseIs(ERYRingPhase::Waiting) && AClubRing::IsFighter(P[0]) && !Ring->IsRunning());
	Use(1);
	TestTrue(TEXT("the second one starts the match"), PhaseIs(ERYRingPhase::Ready));
	Wait(2.6f);
	Overview(TEXT("ring_02_rising"));
	TestTrue(TEXT("round one"), Until(ERYRingPhase::Fight, 6.f) && Ring->IsUpAndClosed());
	for (int32 i = 0; i < 2; ++i)
	{
		const FVector At = Ring->PlaceOf(i) - Stage->Podium;
		TestTrue(TEXT("he stands on the podium"), At.Size2D() < 135.0 && FMath::Abs(At.Z) < 20.0);
	}
	LookAt(0, P[1]->GetActorLocation() + FVector(0.f, 0.f, 50.f));
	LookAt(1, P[0]->GetActorLocation() + FVector(0.f, 0.f, 50.f));
	Wait(0.6f);
	Overview(TEXT("ring_03_fight"));
	Own(TEXT("ring_04_own"), 0);
	TestTrue(TEXT("the ropes hold him"), [&]() { for (int32 k = 0; k < 90; ++k) { P[0]->AddMovementInput(FVector(1.f, 0.2f, 0.f)); Wait(0.016f); } return (Ring->PlaceOf(0) - Stage->Podium).Size2D() < 140.0; }());

	LookAt(2, OnShip(FVector(0.f, 0.f, 110.f)));
	Stage->ServerToss(P[2]);
	TestEqual(TEXT("the audience fills the bowl"), Ring->GetPot(), Stage->TossCost);
	TestEqual(TEXT("from its own pocket"), P[2]->GetStashComponent()->PersonalBlackMarketCoins, 100 - Stage->TossCost);

	// He hits, the other one does not defend himself: he falls or flies, gets up once, and loses the match
	bool bGotUp = false, bFell = false, bPictured = false, bCard = false;
	int32 Punches = 0;
	// The last hit in the middle of the ring: he falls
	P[1]->TeleportTo(OnShip(FVector::ZeroVector) + FVector(0.f, 0.f, P[1]->GetDefaultHalfHeight() + 4.f), FRotator::ZeroRotator, false, true);
	Ring->DizzyNow[1] = 0.99f;
	Ring->HitSide(1, FVector::ForwardVector, 1.f);
	TestTrue(TEXT("he is down and is counted"), PhaseIs(ERYRingPhase::Count) && P[1]->IsTased() && Ring->Match.Loser == 1);
	for (int32 k = 0; k < 1500 && !PhaseIs(ERYRingPhase::Win) && !PhaseIs(ERYRingPhase::Idle); ++k)
	{
		if (PhaseIs(ERYRingPhase::Fight))
		{
			const FVector To = P[1]->GetActorLocation() - P[0]->GetActorLocation();
			PC[0]->SetControlRotation(To.Rotation());
			if (To.Size2D() > 85.0) { P[0]->AddMovementInput(To.GetSafeNormal2D()); }
			if (To.Size2D() < 120.0)
			{
				Ring->ServerKey(P[0], k % 2 ? ERYRingKey::PunchLeft : ERYRingKey::PunchRight);
				++Punches;
				if (!bPictured && Ring->Match.Blue.Dizzy > 45)
				{
					bPictured = true;
					PunchAge = 0.1;
					Ring->bPunchLeft[0] = false;
					Own(TEXT("ring_05_punch"), 0);
					PunchAge = 10.0;
					Overview(TEXT("ring_06_dizzy"));
				}
			}
		}
		else if (PhaseIs(ERYRingPhase::Count))
		{
			if (!bFell) { Wait(1.2f); Overview(TEXT("ring_07_count")); }
			bFell = true;
			if (!bGotUp)
			{
				for (int32 c = 0; c < 60 && PhaseIs(ERYRingPhase::Count); ++c) { Ring->ServerKey(P[1], ERYRingKey::PunchLeft); Wait(0.1f); }
				bGotUp = PhaseIs(ERYRingPhase::Fight);
				TestTrue(TEXT("he presses himself up"), bGotUp);
			}
		}
		else if (PhaseIs(ERYRingPhase::Card) && !bCard && Ring->PhaseAge() > 3.f)
		{
			bCard = true;
			Overview(TEXT("ring_08_card"));
		}
		Wait(0.05f);
	}
	AddInfo(FString::Printf(TEXT("%d punches, fell %d, got up %d, wins %d:%d, round %d"), Punches, bFell, bGotUp, Ring->Match.Red.Wins, Ring->Match.Blue.Wins, Ring->Match.Round));
	TestTrue(TEXT("he fell and got up"), bFell && bGotUp);
	TestTrue(TEXT("he wins the match"), PhaseIs(ERYRingPhase::Win) && Ring->Match.Red.Wins == 2);
	TestEqual(TEXT("the bowl is his"), P[0]->GetStashComponent()->PersonalBlackMarketCoins, 100 + Stage->TossCost);
	Wait(1.f);
	Overview(TEXT("ring_09_won"));
	TestTrue(TEXT("it ends"), Until(ERYRingPhase::Idle, 8.f));
	Wait(0.3f);
	TestTrue(TEXT("she dances again on a free stage"), Stage->GetMoment().Step == FClubMoment::EStep::Dancing && Stage->StageBlock->GetCollisionEnabled() != ECollisionEnabled::NoCollision
		&& (P[0]->GetActorLocation() - OnShip(FVector::ZeroVector)).Size2D() > 140.0 && Ring->RingUp() == 0.f);
	Overview(TEXT("ring_10_after"));

	// Dayi: first he gets it, then he is left alone and has to win
	Wait(2.f);
	Put(0, 66.f, 262.f);
	Use(0);
	Use(0);
	TestTrue(TEXT("against Dayi"), Ring->Match.bDayi && Until(ERYRingPhase::Fight, 8.f));
	int32 Taken = 0;
	bPictured = false;
	for (int32 k = 0; k < 4500 && !PhaseIs(ERYRingPhase::Win) && !PhaseIs(ERYRingPhase::Idle); ++k)
	{
		const FVector To = Stage->GetActorTransform().TransformPosition(FVector(Ring->Dayi.At)) - P[0]->GetActorLocation();
		if (PhaseIs(ERYRingPhase::Fight) && !P[0]->IsTased())
		{
			PC[0]->SetControlRotation(FRotator(0.f, To.Rotation().Yaw, 0.f));
			if (Ring->Match.Round == 1 && To.Size2D() < 120.0) { Ring->ServerKey(P[0], k % 2 ? ERYRingKey::PunchLeft : ERYRingKey::PunchRight); }
			if (Ring->Match.Round == 1 && To.Size2D() > 90.0) { P[0]->AddMovementInput(To.GetSafeNormal2D()); }
			if (!bPictured && Ring->Dayi.Move == ERYRingMove::PunchRight)
			{
				bPictured = true;
				Wait(0.3f);
				Overview(TEXT("ring_11_dayi"));
				Own(TEXT("ring_12_dayi_own"), 0);
			}
		}
		Taken = FMath::Max(Taken, static_cast<int32>(Ring->Match.Red.Dizzy));
		Wait(0.05f);
	}
	AddInfo(FString::Printf(TEXT("Dayi: wins %d:%d, most dizzy %d, coins %d"), Ring->Match.Red.Wins, Ring->Match.Blue.Wins, Taken, P[0]->GetStashComponent()->PersonalBlackMarketCoins));
	TestTrue(TEXT("Dayi hits back"), Taken > 10);
	TestTrue(TEXT("the match against him ends"), PhaseIs(ERYRingPhase::Win));
	Until(ERYRingPhase::Idle, 8.f);

	// Whoever walks away gives the gloves back
	Put(0, 66.f, 262.f);
	Use(0);
	P[0]->TeleportTo(FVector(22050.f, -9000.f, 300.f), FRotator::ZeroRotator, false, true);
	Wait(0.3f);
	TestTrue(TEXT("gloves back"), PhaseIs(ERYRingPhase::Idle) && !AClubRing::IsFighter(P[0]));
	return Close();
}

// G-365: he sits on the stool of a slot machine and pulls its lever; the machine alone, without ship and night. Pictures as above.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYSlotSeatTest, "RocketYard.SlotSeat", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYSlotSeatTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYSlotSeatTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	FURL Url;
	Url.Port = 17896;
	Url.AddOption(TEXT("listen"));
	World->InitializeActorsForPlay(Url);
	World->Listen(Url);
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay();
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 60.f)
		{
			++GFrameCounter;
			World->Tick(LEVELTICK_All, 1.f / 60.f);
		}
	};
	const FTransform Hull(FRotator::ZeroRotator, FVector(0.f, 0.f, 500.f), FVector(3.2f));
	for (const TCHAR* Path : { TEXT("/Game/Art/Ships/Boat_Casino/SM_Boat_Casino.SM_Boat_Casino"), TEXT("/Game/Art/Ships/Boat_Casino/SM_Boat_Casino_Games.SM_Boat_Casino_Games") })
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Path);
		TestNotNull(Path, Mesh);
		AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), Hull, Always);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(Mesh);
		A->SetActorTransform(Hull);
		A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
	}
	ClubStageTestLocal::FPictures Pictures;
	const bool bPictures = Pictures.Open(World);
	APC_PrisonerController* PC = World->SpawnActor<APC_PrisonerController>(APC_PrisonerController::StaticClass(), FTransform::Identity, Always);
	PC->SetAsLocalPlayerController();
	for (const TCHAR* Name : { TEXT("slot_2"), TEXT("slot_cash") })
	{
		ASlotMachine* Slot = World->SpawnActorDeferred<ASlotMachine>(ASlotMachine::StaticClass(), FTransform::Identity, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		Slot->Row = Name;
		const FCasinoGameRow* Row = Slot->GetRow();
		if (!TestTrue(TEXT("the machine has a place"), Row != nullptr)) { break; }
		const FTransform At(FRotator(0.f, Row->Yaw, 0.f), Hull.TransformPosition(Row->Place));
		Slot->FinishSpawning(At);
		ACH_Prisoner* P = World->SpawnActor<ACH_Prisoner>(ACH_Prisoner::StaticClass(), FTransform(FRotator::ZeroRotator, At.TransformPosition(FVector(150.f, 0.f, 96.f))), Always);
		PC->Possess(P);
		P->SetAvatar(FRYAvatarTables::Preset(TEXT("Prisoner_1"))); // his real body, as with a game mode
		FlushAsyncLoading();
		P->GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		for (const FVector& Lamp : { FVector(230.f, -120.f, 220.f), FVector(200.f, 130.f, 200.f) }) // the ship's own ones are not here
		{
			APointLight* Light = World->SpawnActor<APointLight>(APointLight::StaticClass(), FTransform(At.TransformPosition(Lamp)), Always);
			Light->SetMobility(EComponentMobility::Movable);
			Light->PointLightComponent->SetIntensityUnits(ELightUnits::Candelas);
			Light->PointLightComponent->SetIntensity(12.f);
		}
		Wait(0.3f);
		Slot->ServerUse(PC, P);
		TestTrue(TEXT("he sits on its stool and plays"), ASlotMachine::SatOn(P) == Slot && Slot->Player == P && Slot->IsAt(P));
		Wait(0.6f);
		const FVector Before = P->GetMesh()->GetSocketLocation(TEXT("RightHand"));
		const auto Look = [&](const FString& What, const FVector& From)
		{
			if (bPictures)
			{
				if (!P->IsThirdPerson()) { P->ToggleCameraPerspective(); }
				Wait(0.01f);
				Pictures.Shoot(*(FString(Name) + What), nullptr, At.TransformPosition(From), At.TransformPosition(FVector(70.f, 0.f, 95.f)), 70.f);
			}
		};
		if (bPictures) { Pictures.Shoot(*(FString(Name) + TEXT("_own")), P); }
		Look(TEXT("_side"), FVector(110.f, -210.f, 130.f));
		Slot->Spin.At = Slot->ServerNow();
		++Slot->Spin.Count;
		Slot->OnRep_Spin();
		Wait(0.1f);
		Look(TEXT("_pull1"), FVector(110.f, -210.f, 130.f));
		Wait(0.12f);
		FVector Ball, Thumb;
		TestTrue(TEXT("his hand is at the lever"), Slot->GetPull(Ball, Thumb));
		AddInfo(FString::Printf(TEXT("%s: hand to ball %.1f cm, hand moved %.1f cm"), Name, FVector::Dist(P->GetMesh()->GetSocketLocation(TEXT("RightHand")), Ball), FVector::Dist(P->GetMesh()->GetSocketLocation(TEXT("RightHand")), Before)));
		Look(TEXT("_pull2"), FVector(180.f, -170.f, 150.f));
		Slot->Release();
		Wait(0.4f);
		TestTrue(TEXT("he stands beside it again"), !P->IsSeated() && !Slot->Player && FMath::Abs(P->GetActorLocation().Z - P->GetSimpleCollisionHalfHeight() - At.GetLocation().Z) < 15.0);
		P->Destroy();
		Slot->Destroy();
	}
	World->EndPlay(EEndPlayReason::Quit);
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
