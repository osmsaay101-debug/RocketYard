// G-115: the dorm canteen without starting the game: pointing at a product, buying one of each kind, and what the server refuses; the
// cigarettes (G-126), also at a game table (G-142); the finger that points at the shelf and the click that buys (G-210).
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Canteen; Quit" -unattended -nosplash -nullrhi
// With -RenderOffScreen -RYCanteenPictures=<folder> instead of -nullrhi it only writes pictures: his view of every product with the finger on it, and
// with a drink and with a cigarette in his hand.
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/DormCanteen.h"
#include "Activities/DormFixture.h"
#include "Activities/OkeyTable.h"
#include "AssetCompilingManager.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/PointLight.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/WorldSettings.h"
#include "HAL/IConsoleManager.h"
#include "ImageUtils.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Smoking.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "RenderingThread.h"
#include "ShaderCompiler.h"
#include "Tactile/RYTactileComponent.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYCanteenTest, "RocketYard.Canteen", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace CanteenTestLocal
{
	/** G-210: by how many degrees the forefinger, posed bone by bone, misses Target (view axes, hand space); 180 when its tip is out of the picture */
	double FingerMiss(const FRYHandRig& Arms, const FVector& Target)
	{
		constexpr int32 R = FRYHandRig::Right;
		FVector Wrist;
		FQuat Turn;
		URYFirstPersonHands::LayPointer(Arms, Target, FVector(0.0, 6.0, -10.0), 56.0, Wrist, Turn);
		FQuat Turns[FRYHandRig::NumTurns];
		for (int32 i = 0; i < FRYHandRig::NumTurns; ++i)
		{
			Turns[i] = FRYHandRig::PoseTurn(R, ERYHandPose::Point, i);
		}
		TArray<FTransform> Posed = Arms.Ref;
		Arms.PoseHand(R, Turns, Turn, Wrist, Posed);
		const int32 (&Finger)[4] = Arms.Sides[R].Finger[1];
		const FVector Knuckle = Posed[Finger[0]].GetLocation();
		const FVector Tip = Posed[Finger[3] != INDEX_NONE ? Finger[3] : Finger[2]].GetLocation();
		if (Tip.X < 25.0 || FMath::Abs(Tip.Y) > 0.9 * Tip.X || FMath::Abs(Tip.Z) > 0.5 * Tip.X)
		{
			return 180.0;
		}
		return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct((Tip - Knuckle).GetSafeNormal(), (Target - Tip).GetSafeNormal()), -1.0, 1.0)));
	}

	/** -RYCanteenPictures=<folder>: what he sees, as PNG files */
	struct FPictures
	{
		FString Folder;
		USceneCaptureComponent2D* Eye = nullptr;
		UTextureRenderTarget2D* Target = nullptr;

		bool Open(UWorld* World)
		{
			if (!FParse::Value(FCommandLine::Get(), TEXT("RYCanteenPictures="), Folder) || !FApp::CanEverRender())
			{
				return false;
			}
			if (IConsoleVariable* Streaming = IConsoleManager::Get().FindConsoleVariable(TEXT("r.TextureStreaming")))
			{
				Streaming->Set(0);
			}
			FActorSpawnParameters Always;
			Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			ADirectionalLight* Sun = World->SpawnActor<ADirectionalLight>(FVector(300.0, 0.0, 400.0), FRotator(-35.0, 160.0, 0.0), Always);
			Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
			Sun->GetLightComponent()->SetIntensity(5.f);
			APointLight* Lamp = World->SpawnActor<APointLight>(FVector(120.0, 0.0, 215.0), FRotator::ZeroRotator, Always);
			Lamp->PointLightComponent->SetMobility(EComponentMobility::Movable);
			Lamp->PointLightComponent->SetIntensity(2600.f);
			Lamp->PointLightComponent->SetAttenuationRadius(700.f);
			ASceneCapture2D* Holder = World->SpawnActor<ASceneCapture2D>(FVector::ZeroVector, FRotator::ZeroRotator, Always);
			Eye = Holder->GetCaptureComponent2D();
			Target = NewObject<UTextureRenderTarget2D>(Holder);
			Target->InitCustomFormat(1280, 720, PF_B8G8R8A8, false);
			Target->TargetGamma = 2.2f;
			Eye->TextureTarget = Target;
			Eye->CaptureSource = SCS_FinalColorLDR;
			Eye->bCaptureEveryFrame = Eye->bCaptureOnMovement = false;
			Eye->bAlwaysPersistRenderingState = true;
			Eye->PostProcessSettings.bOverride_AutoExposureMethod = true;
			Eye->PostProcessSettings.AutoExposureMethod = AEM_Manual;
			Eye->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
			Eye->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
			return true;
		}

		void Shoot(ACH_Prisoner* P, const AActor* Canteen, const FString& Name) const
		{
			for (const AActor* Of : { static_cast<const AActor*>(P), Canteen }) // the capture belongs to nobody: show what only the owner sees, hide what he does not
			{
				TInlineComponentArray<UPrimitiveComponent*> Parts(Of);
				for (UPrimitiveComponent* C : Parts)
				{
					C->SetHiddenInSceneCapture(C->bOwnerNoSee);
					C->SetOnlyOwnerSee(false);
				}
			}
			UCameraComponent* View = P->FindComponentByClass<UCameraComponent>();
			FMinimalViewInfo Now;
			View->GetCameraView(0.f, Now); // turns it to where he looks
			Eye->SetWorldLocationAndRotation(View->GetComponentLocation(), View->GetComponentRotation());
			Eye->FOVAngle = View->FieldOfView;
			for (int32 i = 0; i < 10; ++i)
			{
				Eye->CaptureScene();
				if (i < 2) // the first ones only ask for the materials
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

bool FRYCanteenTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYCanteenTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay(); // there is no game mode to do it
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
		{
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 30.f);
		}
	};

	auto Close = [World]()
	{
		World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought the next test down
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
	};

	AStaticMeshActor* Ground = World->SpawnActor<AStaticMeshActor>(FVector(0.0, 0.0, -50.0), FRotator::ZeroRotator, Always);
	Ground->SetMobility(EComponentMobility::Movable);
	Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	Ground->SetActorScale3D(FVector(60.0, 60.0, 1.0));
	Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));

	ADormCanteen* Canteen = World->SpawnActor<ADormCanteen>(FVector::ZeroVector, FRotator::ZeroRotator, Always);
	APC_PrisonerController* PC = World->SpawnActor<APC_PrisonerController>(FVector::ZeroVector, FRotator::ZeroRotator, Always);
	ACH_Prisoner* P = World->SpawnActor<ACH_Prisoner>(FVector(170.0, 0.0, 100.0), FRotator::ZeroRotator, Always);
	if (TestTrue(TEXT("canteen, prisoner and controller"), Canteen && PC && P))
	{
		PC->Possess(P);
		PC->SetAsLocalPlayerController();
		if (Canteen->Ids.Num() > 0) // the table of the game
		{
			int32 Of[4] = {};
			for (int32 i = 0; i < Canteen->Ids.Num(); ++i)
			{
				const FRYCanteenRow* Row = Canteen->RowOf(i);
				++Of[static_cast<int32>(Row->Kind)];
				const bool bTea = Row->Kind == ECanteenKind::Tea; // G-174: it is not sold, it fills a glass
				TestTrue(Canteen->Ids[i].ToString() + TEXT(" has a mesh, a name and a price"), Row->Mesh && (bTea ? Row->HandMesh != nullptr : Row->Price > 0) && !Row->DisplayName.IsEmpty());
				TestTrue(Canteen->Ids[i].ToString() + TEXT(": twenty in a pack"), Row->Kind != ECanteenKind::Cigarette || Row->Uses == 20);
			}
			TestTrue(TEXT("four cigarettes, three drinks, a paper roll, tea and four oralets"), Of[0] == 4 && Of[1] == 3 && Of[2] == 1 && Of[3] == 5);

			// ---- G-210: from the middle and from both ends of the counter the finger points straight at every product, also when he looks a little past it
			const USkeletalMesh* ArmMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Art/Characters/G50/SK_Koca_FPArms.SK_Koca_FPArms"));
			FRYHandRig Arms;
			if (TestTrue(TEXT("the arms are there"), ArmMesh && Arms.Init(ArmMesh->GetRefSkeleton())))
			{
				double Worst = 0.0;
				for (int32 i = 0; i < Canteen->Ids.Num(); ++i)
				{
					const FVector Product = Canteen->MiddleOf(*Canteen->RowOf(i));
					for (const double Stands : { -95.0, 0.0, 95.0 })
					{
						const FVector From(165.0, Stands, 165.0);
						for (const double Past : { -10.0, 0.0, 10.0 })
						{
							const FTransform Look((Product + FVector(0.0, Past, 0.5 * Past) - From).Rotation(), From);
							Worst = FMath::Max(Worst, CanteenTestLocal::FingerMiss(Arms, Look.InverseTransformPosition(Product) / 0.55));
						}
					}
				}
				AddInfo(FString::Printf(TEXT("the finger misses by %.3f degrees at most"), Worst));
				TestTrue(TEXT("the finger points straight at every product"), Worst < 1.0);
			}

			CanteenTestLocal::FPictures Pictures;
			if (Pictures.Open(World))
			{
				P->TeleportTo(FVector(165.0, 0.0, P->GetDefaultHalfHeight() + 3.0), FRotator(0.f, 180.f, 0.f), false, true);
				Wait(0.6f);
				auto Shoot = [&](int32 Product, const TCHAR* With)
				{
					FVector From, To;
					P->GetInteractionTrace(From, To);
					PC->SetControlRotation((Canteen->MiddleOf(*Canteen->RowOf(Product)) - From).Rotation());
					Wait(1.f);
					Pictures.Shoot(P, Canteen, FString::Printf(TEXT("%02d_%s%s"), Product, *Canteen->Ids[Product].ToString(), With));
				};
				for (int32 i = 0; i < Canteen->Ids.Num(); ++i)
				{
					Shoot(i, TEXT(""));
				}
				P->GetStashComponent()->PersonalBlackMarketCoins = 100;
				Canteen->ServerBuy(P, Canteen->NumberOf(TEXT("Kola")));
				Wait(1.5f);
				Shoot(0, TEXT("_drink"));
				Canteen->InHand.Reset();
				P->GetSmokingComponent()->ServerAdd(TEXT("Samsun"), 4);
				P->GetSmokingComponent()->HandleKey();
				Wait(1.5f);
				Shoot(0, TEXT("_cigarette"));
				Close();
				return true;
			}
		}
		else
		{
			AddInfo(TEXT("DT_Canteen is not there yet: only the test's own table"));
		}

		// Its own prices, so that the balance can change
		Canteen->Table = NewObject<UDataTable>(Canteen);
		Canteen->Table->RowStruct = FRYCanteenRow::StaticStruct();
		enum { Smoke, Cola, Roll, Tea, Kiwi };
		const TCHAR* Names[] = { TEXT("Sigara"), TEXT("Kola"), TEXT("Rulo"), TEXT("Cay"), TEXT("Kivi") };
		for (int32 i = 0; i < 5; ++i)
		{
			FRYCanteenRow Row;
			Row.DisplayName = FText::FromString(Names[i]);
			Row.Kind = static_cast<ECanteenKind>(FMath::Min<int32>(i, Tea));
			Row.Price = 20;
			Row.Uses = i == Smoke ? 2 : i >= Tea ? 3 : 1;
			Row.Energy = i == Cola ? 35.f : 0.f;
			Row.BoostSeconds = i == Cola ? 15.f : 0.f;
			Row.Place = FVector(60.0, (i - 1) * 44.0, 112.0);
			if (i >= Tea) { Row.Place = FVector(82.0, i == Tea ? -4.0 : -21.0, 104.0); }
			Canteen->Table->AddRow(Names[i], Row);
		}
		Canteen->FillShelf();

		int32& Coins = P->GetStashComponent()->PersonalBlackMarketCoins;
		auto Stand = [&](double Far) { P->TeleportTo(FVector(Far, 0.0, P->GetDefaultHalfHeight() + 3.0), FRotator(0.f, 180.f, 0.f), false, true); Wait(0.6f); };
		auto Has = [&]() { return ADormCanteen::TreatOf(P) ? static_cast<int32>(ADormCanteen::TreatOf(P)->Product) : INDEX_NONE; };

		// ---- pointing
		Stand(170.0);
		Coins = 50;
		for (int32 i = 0; i < 4; ++i)
		{
			FVector Eye, End;
			P->GetInteractionTrace(Eye, End);
			PC->SetControlRotation((Canteen->MiddleOf(*Canteen->RowOf(i)) - Eye).Rotation());
			TestEqual(FString(Names[i]) + TEXT(": he points at it"), Canteen->ProductAt(P), i);
		}
		PC->SetControlRotation(FRotator(0.f, 0.f, 0.f));
		TestEqual(TEXT("he looks away"), Canteen->ProductAt(P), static_cast<int32>(INDEX_NONE));

		// ---- refused
		Stand(600.0);
		Canteen->ServerBuy(P, Cola);
		TestTrue(TEXT("too far away: nothing bought, nothing paid"), Has() == INDEX_NONE && Coins == 50);
		Stand(170.0);
		Coins = 19;
		Canteen->ServerBuy(P, Cola);
		TestTrue(TEXT("too little money: nothing bought, nothing paid"), Has() == INDEX_NONE && Coins == 19);
		Wait(0.6f);
		Coins = 100;
		Canteen->ServerBuy(P, 7);
		TestTrue(TEXT("no such product"), Has() == INDEX_NONE && Coins == 100);

		// ---- the paper roll and the clock
		Canteen->ServerBuy(P, Roll);
		TestTrue(TEXT("a paper roll for 20"), Has() == Roll && Coins == 80);
		TestTrue(TEXT("it leaves the hand"), ADormCanteen::TakePaper(P) && Has() == INDEX_NONE && !ADormCanteen::TakePaper(P));
		Canteen->ServerBuy(P, Roll);
		TestTrue(TEXT("again at once: refused"), Has() == INDEX_NONE && Coins == 80);
		Wait(0.6f);
		Canteen->ServerBuy(P, Roll);
		TestTrue(TEXT("a moment later: sold"), Has() == Roll && Coins == 60);
		Wait(0.6f);
		Canteen->ServerBuy(P, Cola);
		TestTrue(TEXT("one thing in the hand at a time"), Has() == Roll && Coins == 60);
		ADormFixture* Holder = World->SpawnActorDeferred<ADormFixture>(ADormFixture::StaticClass(), FTransform(FVector(200.0, 100.0, 0.0)), nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		Holder->Type = EDormFixture::Paper;
		Holder->Paper.TearsLeft = 1;
		Holder->FinishSpawning(FTransform(FVector(200.0, 100.0, 0.0)));
		Wait(0.5f);
		IInteractableInterface::Execute_Interact(Holder, PC);
		TestTrue(TEXT("a holder with paper in it does not take the roll"), Has() == Roll);
		Holder->Paper.TearsLeft = 0;
		Wait(0.5f);
		IInteractableInterface::Execute_Interact(Holder, PC);
		TestTrue(TEXT("an empty holder does"), Has() == INDEX_NONE && Holder->Paper.TearsLeft == Holder->TearsPerRoll);

		// ---- the drink
		Wait(0.6f);
		Canteen->ServerBuy(P, Cola);
		TestTrue(TEXT("a drink for 20"), Has() == Cola && Coins == 40);
		Wait(0.6f);
		P->GetStaminaComponent()->DrainStamina(80.f);
		const float Before = P->GetStaminaComponent()->GetCurrentStamina();
		Canteen->ServerUse(P);
		TestTrue(TEXT("it gives its energy and makes him fast"), P->GetStaminaComponent()->GetCurrentStamina() >= Before + 34.9f && P->GetStaminaComponent()->IsBoosted());
		Wait(2.f);
		TestTrue(TEXT("the empty can is gone"), Has() == INDEX_NONE);

		// ---- G-210: a click buys what the finger of a free hand shows
		{
			FVector Eye, End;
			P->GetInteractionTrace(Eye, End);
			PC->SetControlRotation((Canteen->MiddleOf(*Canteen->RowOf(Cola)) - Eye).Rotation());
			Coins = 60;
			PC->bShowMouseCursor = false;
			TestTrue(TEXT("a free hand points"), ADormCanteen::CanPoint(P));
			TestTrue(TEXT("a click buys what it shows"), ADormCanteen::HandleClick(P) && Has() == Cola && Coins == 40);
			TestFalse(TEXT("a hand with a can in it does not point"), ADormCanteen::CanPoint(P));
			Wait(0.6f);
			Canteen->ServerUse(P);
			Wait(2.f);
			TestTrue(TEXT("this one is empty too"), Has() == INDEX_NONE && Coins == 40);
		}

		// ---- the tea stove (G-174): a glass is filled, nothing is sold
		Canteen->ServerBuy(P, Tea);
		TestTrue(TEXT("no glass, no tea, nothing paid"), Has() == INDEX_NONE && Coins == 40);
		TestTrue(TEXT("an empty glass into his hand"), Canteen->ServerGiveGlass(P, 0) && Has() == Tea && ADormCanteen::HoldsGlass(P) && Canteen->NumGlasses() == 1);
		Wait(1.f);
		TestTrue(TEXT("the empty glass stays there"), ADormCanteen::HoldsGlass(P));
		{
			FVector Eye, End;
			P->GetInteractionTrace(Eye, End);
			auto At = [&](int32 Product) { PC->SetControlRotation((Canteen->MiddleOf(*Canteen->RowOf(Product)) - Eye).Rotation()); return Canteen->ProductAt(P); };
			TestTrue(TEXT("with it he gets the tea or the oralet he points at"), At(Tea) == Tea && At(Kiwi) == Kiwi);
			TestTrue(TEXT("nothing that is for sale is in the way"), Canteen->IsTea(At(Cola)) && Canteen->IsTea(At(Smoke)));
			Canteen->ShutterUp = 0.f;
			TestTrue(TEXT("also when the shutter is down"), At(Kiwi) == Kiwi);
			Canteen->ShutterUp = 1.f;
			Canteen->ServerBuy(P, Kiwi);
			TestTrue(TEXT("a kiwi one, for nothing"), Has() == Kiwi && ADormCanteen::TreatOf(P)->UsesLeft == 3 && Coins == 40);
			TestEqual(TEXT("with a full one he can point at a pack"), At(Smoke), static_cast<int32>(Smoke));
			Wait(0.6f);
		}
		Canteen->ServerBuy(P, Tea);
		TestTrue(TEXT("tea in its place"), Has() == Tea && ADormCanteen::TreatOf(P)->UsesLeft == 3 && Coins == 40);
		Wait(0.6f);
		const float Same = P->GetStaminaComponent()->GetCurrentStamina();
		Canteen->ServerUse(P);
		TestTrue(TEXT("a sip, it gives nothing"), ADormCanteen::TreatOf(P) && ADormCanteen::TreatOf(P)->UsesLeft == 2 && P->GetStaminaComponent()->GetCurrentStamina() <= Same);
		TestTrue(TEXT("the glass is taken out of his hand with two in it"), Canteen->ServerTakeGlass(P) == 2 && Has() == INDEX_NONE && Canteen->NumGlasses() == 0);
		Wait(2.f);

		// ---- the cigarettes (G-126): the pack goes into the pocket
		Canteen->ServerBuy(P, Smoke);
		UCOMP_Smoking* Smoking = P->GetSmokingComponent();
		TestTrue(TEXT("a pack of two for 20, his hand stays free"), Has() == INDEX_NONE && Smoking->CountInPocket() == 2 && Coins == 20);
		Smoking->HandleKey();
		TestTrue(TEXT("the key takes one out"), Smoking->IsOut() && !Smoking->IsLit() && Smoking->CountInPocket() == 2); // G-174: it counts when it is lit
		Wait(1.2f);
		Smoking->HandlePress();
		Wait(1.6f);
		TestTrue(TEXT("a click lights it"), Smoking->IsLit() && Smoking->CountInPocket() == 1);
		Smoking->HandlePress();
		Wait(0.8f);
		TestTrue(TEXT("the button draws"), Smoking->IsDrawing());
		Smoking->HandleRelease();
		Wait(1.f);
		TestTrue(TEXT("until it is let go"), Smoking->IsLit() && !Smoking->IsDrawing());
		const float Rested = P->GetStaminaComponent()->GetCurrentStamina();
		Smoking->HandlePress();
		Wait(2.5f);
		TestTrue(TEXT("too long a draw: he coughs"), !Smoking->IsDrawing() && P->GetStaminaComponent()->GetCurrentStamina() < Rested);
		Wait(1.5f);
		Smoking->HandleKey();
		TestTrue(TEXT("the key throws a lit one away"), !Smoking->IsOut() && Smoking->CountInPocket() == 1);
		Wait(1.f);
		Stand(400.0);
		Smoking->HandleKey();
		Wait(1.2f);
		P->GetCarryComponent()->Server_DropHeld();
		TActorIterator<ACanteenItem> Item(World);
		if (TestTrue(TEXT("the drop key lays the pack down with the unlit one"), !Smoking->IsOut() && Smoking->CountInPocket() == 0 && Item && Item->UsesLeft == 1))
		{
			ACanteenItem* There = *Item;
			Wait(0.6f);
			IInteractableInterface::Execute_Interact(There, PC);
			TestTrue(TEXT("and it can be taken again"), Smoking->CountInPocket() == 1);
		}

		// ---- at a game table the key does it all, the mouse belongs to the game (G-142)
		Smoking->ServerAdd(Names[Smoke], 4);
		AOkeyTable* Table = World->SpawnActor<AOkeyTable>(FVector(-900.0, 0.0, 0.0), FRotator::ZeroRotator, Always);
		auto Sit = [&]()
		{
			P->TeleportTo(FVector(-900.0, -130.0, P->GetDefaultHalfHeight() + 3.0), FRotator(0.f, 90.f, 0.f), false, true);
			Wait(0.8f);
			IInteractableInterface::Execute_Interact(Table, PC);
			Wait(0.5f);
			return ASeatedGameTable::SatOn(P) == Table;
		};
		if (TestTrue(TEXT("he sits at the okey table"), Sit()))
		{
			Smoking->HandleKey();
			Smoking->HandleKeyRelease();
			Wait(3.2f);
			TestTrue(TEXT("table: one press takes it out and lights it"), Smoking->IsLit());
			Smoking->HandleKey();
			Wait(0.6f);
			Smoking->HandleRelease();
			Wait(0.2f);
			TestTrue(TEXT("table: the key draws, and a click for the game does not end it"), Smoking->IsDrawing());
			Smoking->HandleKeyRelease();
			Wait(1.f);
			TestTrue(TEXT("table: until the key is let go"), Smoking->IsLit() && !Smoking->IsDrawing());
			P->GetTactileComponent()->LocalRequestEnd();
			Wait(1.f);
			TestTrue(TEXT("he gets up with it"), !P->IsSeated() && Smoking->IsLit());
			TestTrue(TEXT("and sits down with it"), Sit() && Smoking->IsLit());
		}
	}
	Close();
	return true;
}

#endif
