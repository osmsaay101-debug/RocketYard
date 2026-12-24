// G-103 without starting the game: the real game mode as the host has it, two prisoners (the host and a guest) and everything they can hold.
// What the drop key lets go of lies on the ground once, on this side of the wall, and the other one can take it.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.DropKey; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RY_PersistTypes.h"
#include "Core/RYTestLibrary.h"
#include "Core/RYUseKeys.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Escape/RocketChair.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Props/SportsBall.h"
#include "WorkStations/BrakeCart.h"
#include "Player/ItemPickupActor.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYDropKeyTest, "RocketYard.DropKey", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace DropKeyTestLocal
{
	struct FYard
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		APC_PrisonerController* PC[2] = {};
		ACH_Prisoner* P[2] = {};
		AStaticMeshActor* Wall = nullptr;
		bool bListens = false;

		FYard()
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYDropKeyWorld"));
			World = Game->GetWorld();
			FURL Url;
			Url.Port = 17896;
			Url.AddOption(TEXT("listen"));
			World->SetGameMode(Url);
			World->InitializeActorsForPlay(Url);
			bListens = World->Listen(Url) && World->GetNetMode() == NM_ListenServer;
			Block(FVector(0.f, 0.f, -50.f), FVector(200.f, 60.f, 1.f));
			World->BeginPlay();
			for (int32 i = 0; i < 2; ++i)
			{
				PC[i] = Spawn<APC_PrisonerController>(FVector::ZeroVector);
				P[i] = Spawn<ACH_Prisoner>(FVector(0.f, i * 400.f, 100.f));
				PC[i]->Possess(P[i]);
			}
			PC[0]->SetAsLocalPlayerController(); // the host
			P[1]->SetAutonomousProxy(true); // the guest
			Wall = Block(FVector(0.f, 0.f, -900.f), FVector(0.1f, 6.f, 4.f));
			Wait(0.5f);
		}

		~FYard()
		{
			World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought the next test down
			Game->Shutdown();
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
			Game->RemoveFromRoot();
		}

		template <typename T>
		T* Spawn(const FVector& At) const
		{
			FActorSpawnParameters Always;
			Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			return World->SpawnActor<T>(T::StaticClass(), At, FRotator::ZeroRotator, Always);
		}

		AStaticMeshActor* Block(const FVector& At, const FVector& Size) const
		{
			AStaticMeshActor* A = Spawn<AStaticMeshActor>(At);
			A->SetMobility(EComponentMobility::Movable);
			A->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
			A->SetActorScale3D(Size);
			A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			return A;
		}

		void Wait(float Seconds) const
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 30.f);
			}
		}

		/** Stands there, looks along +X and a little down */
		void Stand(int32 i, const FVector& Feet, float Yaw = 0.f) const
		{
			P[i]->TeleportTo(Feet + FVector(0.0, 0.0, P[i]->GetDefaultHalfHeight() + 3.0), FRotator(0.f, Yaw, 0.f), false, true);
			PC[i]->SetControlRotation(FRotator(-20.f, Yaw, 0.f));
			if (i == 1)
			{
				P[i]->GetCharacterMovement()->SetMovementMode(MOVE_Walking); // what the guest's own moves tell the server
			}
			Wait(0.2f);
		}

		void Press(int32 i) const { P[i]->GetCarryComponent()->HandleDropKey(); }
	};

	/** One kind of thing: how it comes into the world and into the hands */
	struct FKind
	{
		const TCHAR* Name;
		TFunction<AActor*(const FVector&)> Pop;
		/** > 0: a bought tool, which is in the belt and not an actor while somebody has it */
		int32 ToolSlot = 0;
	};
}

bool FRYDropKeyTest::RunTest(const FString& Parameters)
{
	using namespace DropKeyTestLocal;

	// ---- 1. The key is nobody else's
	TestEqual(TEXT("the key"), RYUseKeys::DropKey(), FKey(EKeys::Q));
	for (const ERYUse Use : { ERYUse::Take, ERYUse::Use, ERYUse::Ride, ERYUse::Hold })
	{
		TestTrue(TEXT("no other use has it"), RYUseKeys::KeyOf(Use) != RYUseKeys::DropKey());
	}
	TestTrue(TEXT("nor a tied rocket chair"), RYUseKeys::UntieKey() != RYUseKeys::DropKey());

	FYard Yard;
	UWorld* World = Yard.World;
	TestTrue(TEXT("the world listens"), Yard.bListens);
	auto Carry = [&](int32 i) { return Yard.P[i]->GetCarryComponent(); };
	auto Actors = [World]()
	{
		int32 Sum = 0;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			// The game mode brings its own people and things as time goes by
			Sum += It->IsA<ACaveOddity>() || It->IsA<ASportsBall>() || It->IsA<ACaughtSeaActor>() || It->IsA<ARocketChair>() || It->IsA<AItemPickupActor>();
		}
		return Sum;
	};
	auto ToolOnGround = [World](int32 Slot, int32& OutNum)
	{
		ACaveOddity* Found = nullptr;
		OutNum = 0;
		for (TActorIterator<ACaveOddity> It(World); It; ++It)
		{
			if (It->GetToolSlot() == Slot)
			{
				Found = *It;
				++OutNum;
			}
		}
		return Found;
	};

	// ---- 2. Empty hands
	const int32 Before = Actors();
	TestTrue(TEXT("empty hands: no hint"), Carry(0)->GetDropHint(true).IsEmpty() && Carry(0)->GetDropHint(false).IsEmpty());
	for (int32 i = 0; i < 2; ++i)
	{
		Yard.Press(i);
		Carry(i)->Server_DropHeld();
		Yard.Wait(0.5f);
	}
	TestEqual(TEXT("empty hands: nothing comes out of them"), Actors(), Before);

	// ---- 3. Everything that can be held, dropped by the host in the open, taken by the guest and dropped by him before a wall
	FInventoryItemData Wood;
	Wood.ItemId = TEXT("Wood");
	Wood.DisplayName = FText::FromString(TEXT("Odun"));
	Wood.Category = EItemCategory::LegalQuota;
	Wood.QuotaValue = 1;
	Wood.Quantity = 3;
	ARocketSiteBase* Site = Yard.Spawn<ARocketSiteBase>(FVector(-7000.0, 0.0, 0.0));
	auto Find = [World](const TCHAR* Row) { return [World, Row](const FVector& At) -> AActor* { return ACaveOddity::Pop(World, FName(Row), At, FVector::ZeroVector); }; };
	const FKind Kinds[] = {
		{ TEXT("three logs"), [&](const FVector& At) -> AActor* { return ACaveOddity::PopGoods(World, Wood, At, FVector::ZeroVector); } },
		{ TEXT("a basket with corn"), [&](const FVector& At) -> AActor* { return ACaveOddity::PopBasket(World, 4, At); } },
		{ TEXT("a drum"), Find(TEXT("Drum")) },
		{ TEXT("the golden toilet"), Find(TEXT("GoldToilet")) },
		{ TEXT("a football"), [&](const FVector& At) -> AActor* { return Yard.Spawn<ASportsBall>(At); } },
		{ TEXT("a living fish"), [&](const FVector& At) -> AActor*
			{
				ACaughtSeaActor* Fish = Yard.Spawn<ACaughtSeaActor>(At);
				Fish->InitCatch(ESeaCatchType::Mackerel, At, At, At + FVector(0.0, 9000.0, 0.0), -500.f, Yard.P[0]);
				return Fish;
			} },
		{ TEXT("a rocket chair"), [&](const FVector& At) -> AActor*
			{
				ARocketChair* Chair = Yard.Spawn<ARocketChair>(At);
				Chair->ServerSetup(Site, 0, INDEX_NONE);
				return Chair;
			} },
		{ TEXT("the soil vacuum"), Find(TEXT("Tool_SoilVacuum")), 5 },
		{ TEXT("the chainsaw"), Find(TEXT("Tool_ChainSaw")), 6 },
		{ TEXT("the sickle"), Find(TEXT("Tool_Sickle")), 7 },
		{ TEXT("the net"), Find(TEXT("Tool_FishingNet")), 8 },
	};
	double X = -5000.0;
	for (const FKind& Kind : Kinds)
	{
		X += 900.0;
		const FString Name(Kind.Name);
		const FVector Feet(X, 0.0, 0.0);
		Yard.Stand(0, Feet);
		AActor* Thing = Kind.Pop(Feet + FVector(110.0, 0.0, 45.0));
		if (!TestNotNull(*Name, Thing))
		{
			continue;
		}
		Yard.Wait(1.2f);
		ACaughtSeaActor* Fish = Cast<ACaughtSeaActor>(Thing);
		auto InHands = [&](int32 i)
		{
			return Kind.ToolSlot > 0 ? ACaveOddity::OwnsTool(Yard.P[i], Kind.ToolSlot) && Yard.P[i]->GetEquippedToolSlot() == Kind.ToolSlot
				: Fish ? Yard.P[i]->GetHeldFloppingFish() == Fish : Yard.P[i]->GetCarriedActor() == Thing;
		};
		auto Take = [&](int32 i)
		{
			if (Cast<ARocketChair>(Thing))
			{
				Yard.Stand(i, FVector(Thing->GetActorLocation().X - 75.0, Thing->GetActorLocation().Y, 0.0)); // it came to the site's own spot
			}
			Thing->IsA<ASportsBall>() ? Yard.P[i]->GetInteractionComponent()->Server_TakeBall() : IInteractableInterface::Execute_Interact(Thing, Yard.PC[i]);
			Yard.Wait(0.5f);
		};
		/** There is one of it, and where it is */
		auto OnGround = [&]() -> AActor*
		{
			if (Kind.ToolSlot == 0)
			{
				return Thing;
			}
			int32 Num = 0;
			Thing = ToolOnGround(Kind.ToolSlot, Num);
			TestEqual(Name + TEXT(": one of it lies there"), Num, 1);
			return Thing;
		};

		Take(0);
		if (!TestTrue(Name + TEXT(": the host takes it"), InHands(0)))
		{
			continue;
		}
		const FString Hint = Carry(0)->GetDropHint(Kind.ToolSlot > 0);
		TestTrue(FString::Printf(TEXT("%s: the hint names the key (%s)"), Kind.Name, *Hint), Hint.StartsWith(TEXT("[Q] Yere At")));
		TestTrue(Name + TEXT(": the hint of a tool does not hang on other lines"), Kind.ToolSlot == 0 || Carry(0)->GetDropHint(false).IsEmpty());
		if (Fish)
		{
			Fish->ApplySlapFromHolder(Yard.P[0]);
		}

		// The host's drop, and the key hammered
		const FVector HostAt = Yard.P[0]->GetActorLocation();
		const int32 Have = Actors() + (Kind.ToolSlot > 0 ? 1 : 0);
		Yard.Press(0);
		TestFalse(Name + TEXT(": it is out of his hands"), InHands(0));
		for (int32 n = 0; n < 5; ++n)
		{
			Yard.Press(0);
			Yard.Wait(0.05f);
		}
		TestEqual(Name + TEXT(": pressed again and again there is still only one"), Actors(), Have);
		AActor* Lies = OnGround();
		if (!Lies)
		{
			continue;
		}
		Yard.Wait(Fish ? 0.1f : 1.f);
		FVector Middle, Half;
		Lies->GetActorBounds(true, Middle, Half);
		FVector Off = Lies->GetActorLocation() - HostAt;
		AddInfo(FString::Printf(TEXT("%s: lies %.0f before and %.0f beside him, underside %.1f above the ground"), Kind.Name, Off.X, Off.Y, Middle.Z - Half.Z));
		TestTrue(Name + TEXT(": it lies before him"), Off.X > 20.0 && Off.X < 200.0 && FMath::Abs(Off.Y) < 60.0);
		TestTrue(Name + TEXT(": on the ground, not in it"), Middle.Z - Half.Z > -6.0 && Middle.Z - Half.Z < 45.0);

		// The guest takes it, as it is
		Yard.Stand(0, Feet + FVector(-300.0, 500.0, 0.0));
		Yard.Stand(1, Feet);
		Take(1);
		if (!TestTrue(Name + TEXT(": the guest takes it"), InHands(1) && !InHands(0)))
		{
			continue;
		}
		if (const ACaveOddity* Piece = Kind.ToolSlot ? nullptr : Cast<ACaveOddity>(Thing); Piece && Piece->IsBasket())
		{
			TestEqual(Name + TEXT(": the corn is still in it"), Piece->GetCorn(), 4);
		}
		else if (FInventoryItemData Item; Piece && Piece->IsGoodsPiece() && Piece->AsGoods(Item))
		{
			TestEqual(Name + TEXT(": as many as before"), Item.Quantity, 3);
		}
		if (Fish)
		{
			TestEqual(Name + TEXT(": the slap it had still counts"), Fish->GetSlapsRemaining(), 1);
		}
		int32 Left = 0;
		if (Kind.ToolSlot > 0)
		{
			ToolOnGround(Kind.ToolSlot, Left);
			TestEqual(Name + TEXT(": what he has in his hand lies nowhere"), Left, 0);
		}

		// The guest's drop with his face to a wall
		// (a chair goes back to its rocket by itself when it is carried off too far)
		const FVector ByWall = Cast<ARocketChair>(Thing) ? FVector(Yard.P[1]->GetActorLocation().X - 250.0, -500.0, 0.0) : Feet + FVector(0.0, -900.0, 0.0);
		Yard.Stand(1, ByWall);
		const double WallX = Yard.P[1]->GetActorLocation().X + 52.0;
		Yard.Wall->SetActorLocation(FVector(WallX, ByWall.Y, 200.0));
		Yard.Wait(0.1f);
		Yard.Press(1);
		TestFalse(Name + TEXT(": the guest lets go before the wall"), InHands(1));
		Lies = OnGround();
		Yard.Wait(Fish ? 0.1f : 1.5f);
		if (Lies)
		{
			Off = Lies->GetActorLocation() - Yard.P[1]->GetActorLocation();
			AddInfo(FString::Printf(TEXT("%s, before the wall: %.0f before and %.0f beside him, height %.0f"), Kind.Name, Off.X, Off.Y, Lies->GetActorLocation().Z));
			TestTrue(Name + TEXT(": it stays on this side of the wall"), Lies->GetActorLocation().X < WallX && Off.Size2D() < 260.0);
			TestTrue(Name + TEXT(": and above the ground"), Lies->GetActorLocation().Z > -6.0);
		}
		Yard.Wall->SetActorLocation(FVector(0.0, 0.0, -900.0));

		// At the edge of the ground: it does not fall off the world
		if (Lies && !Lies->IsA<ARocketChair>())
		{
			Yard.Wait(0.5f);
			Thing = Lies;
			Yard.Stand(1, FVector(Lies->GetActorLocation().X - 60.0, Lies->GetActorLocation().Y, 0.0));
			Take(1);
			if (TestTrue(Name + TEXT(": taken once more"), InHands(1)))
			{
				Yard.Stand(1, FVector(X, 2975.0, 0.0), 90.f);
				Yard.Press(1);
				Lies = OnGround();
				Yard.Wait(Fish ? 0.1f : 2.f);
				TestTrue(Name + TEXT(": at the edge it stays up here"), Lies && (Lies->IsA<ASportsBall>() || Lies->GetActorLocation().Z > -6.0));
			}
		}
		if (Lies)
		{
			Lies->Destroy();
		}
		Yard.Wait(0.1f);
	}

	// ---- 4. Tools: whose they are
	Yard.Stand(0, FVector(6500.0, 0.0, 0.0));
	Yard.Stand(1, FVector(6500.0, 200.0, 0.0));
	UCOMP_PrisonerTools* Tools = Yard.P[0]->GetToolsComponent();
	for (int32 Slot = 1; Slot <= 3; ++Slot)
	{
		Tools->Server_EquipToolSlot(Slot);
		TestTrue(TEXT("pick, axe and rod: no hint"), Carry(0)->GetDropHint(true).IsEmpty());
		const int32 Num = Actors();
		Yard.Press(0);
		Carry(0)->Server_DropHeld();
		Yard.Wait(0.4f);
		TestTrue(TEXT("pick, axe and rod stay in his hand"), Yard.P[0]->GetEquippedToolSlot() == Slot && Actors() == Num);
	}
	Yard.P[0]->GetStashComponent()->bHasChainSaw = true;
	Yard.P[1]->GetStashComponent()->bHasChainSaw = true;
	Tools->Server_EquipToolSlot(6);
	Yard.Press(0);
	int32 Num = 0;
	ACaveOddity* Saw = ToolOnGround(6, Num);
	Yard.Wait(1.f);
	if (TestTrue(TEXT("he puts his chainsaw down"), Saw && Num == 1 && !Yard.P[0]->GetStashComponent()->bHasChainSaw && Yard.P[0]->GetEquippedToolSlot() == 0))
	{
		Tools->Server_EquipToolSlot(6);
		TestEqual(TEXT("it is not in his belt any more"), Yard.P[0]->GetEquippedToolSlot(), 0);
		IInteractableInterface::Execute_Interact(Saw, Yard.PC[1]);
		ToolOnGround(6, Num);
		TestEqual(TEXT("who has one already leaves it lying"), Num, 1);

		// A saved game brings it back where it lies
		TArray<FRYSavedGoods> Saved;
		ACaveOddity::SaveGoods(World, Saved);
		const FVector At = Saw->GetActorLocation();
		Saw->Destroy();
		ACaveOddity::LoadGoods(World, Saved.FilterByPredicate([](const FRYSavedGoods& G) { return G.ToolSlot == 6; }));
		Yard.Wait(1.f);
		Saw = ToolOnGround(6, Num);
		TestTrue(TEXT("a saved game brings it back"), Saw && Num == 1 && FVector::Dist2D(Saw->GetActorLocation(), At) < 30.0);
		if (Saw)
		{
			IInteractableInterface::Execute_Interact(Saw, Yard.PC[0]);
			ToolOnGround(6, Num);
			TestTrue(TEXT("and he takes it again"), Num == 0 && Yard.P[0]->GetStashComponent()->bHasChainSaw && Yard.P[0]->GetEquippedToolSlot() == 6);
		}
	}

	// ---- 5. The sickle in the hand, the basket on the back: one press each, and not two at once
	Tools->Server_EquipToolSlot(0);
	Yard.Stand(0, FVector(7300.0, 0.0, 0.0));
	Yard.P[0]->GetStashComponent()->bHasSickle = true;
	ACaveOddity* Basket = ACaveOddity::PopBasket(World, 2, FVector(7400.0, 0.0, 30.0));
	Yard.Wait(1.f);
	IInteractableInterface::Execute_Interact(Basket, Yard.PC[0]);
	Yard.Wait(0.5f);
	Tools->Server_EquipToolSlot(7);
	if (TestTrue(TEXT("sickle and basket"), ACaveOddity::OnBackOf(Yard.P[0]) == Basket))
	{
		Yard.Press(0);
		Yard.Press(0);
		ToolOnGround(7, Num);
		TestTrue(TEXT("first the sickle"), Num == 1 && Yard.P[0]->GetCarriedActor() == Basket);
		Yard.Wait(0.5f);
		Yard.Press(0);
		TestTrue(TEXT("then the basket"), !Yard.P[0]->GetCarriedActor() && IsValid(Basket) && Basket->GetCorn() == 2);
	}

	// ---- 6. When the key does nothing
	Yard.Stand(0, FVector(8200.0, 0.0, 0.0));
	ACaveOddity* Log = ACaveOddity::PopGoods(World, Wood, FVector(8300.0, 0.0, 30.0), FVector::ZeroVector);
	Yard.Wait(1.f);
	IInteractableInterface::Execute_Interact(Log, Yard.PC[0]);
	Yard.Wait(0.5f);
	auto Holds = [&] { return Yard.P[0]->GetCarriedActor() == Log; };
	TestTrue(TEXT("a log for the last part"), Holds());
	Yard.PC[0]->bShowMouseCursor = true;
	Yard.Press(0);
	TestTrue(TEXT("a window is open (or he types in it): he keeps it"), Holds());
	Yard.PC[0]->bShowMouseCursor = false;
	bool& bTased = *ACH_Prisoner::StaticClass()->FindPropertyByName(TEXT("bIsTased"))->ContainerPtrToValuePtr<bool>(Yard.P[0]);
	FRYSeatState& Seat = *ACH_Prisoner::StaticClass()->FindPropertyByName(TEXT("SeatState"))->ContainerPtrToValuePtr<FRYSeatState>(Yard.P[0]);
	bTased = true;
	Yard.Press(0);
	Carry(0)->Server_DropHeld();
	TestTrue(TEXT("tased: the key is dead, on the server too"), Holds() && Carry(0)->GetDropHint(false).IsEmpty());
	bTased = false;
	Seat.Seat = Yard.Wall->GetRootComponent();
	Seat.Pose = ERYSeatPose::Sofa;
	TestTrue(TEXT("he counts as seated"), Yard.P[0]->IsSeated());
	Yard.Press(0);
	Carry(0)->Server_DropHeld();
	TestTrue(TEXT("seated: the same"), Holds() && Carry(0)->GetDropHint(false).IsEmpty());
	Seat.Seat = nullptr;
	Seat.Pose = ERYSeatPose::None;
	Yard.Press(0);
	TestFalse(TEXT("on his feet again it works"), Holds());

	// ---- 7. The other side of a heavy find
	Yard.Stand(0, FVector(8900.0, 0.0, 0.0));
	ACaveOddity* Toilet = ACaveOddity::Pop(World, TEXT("GoldToilet"), FVector(9010.0, 0.0, 60.0), FVector::ZeroVector);
	Yard.Wait(1.f);
	IInteractableInterface::Execute_Interact(Toilet, Yard.PC[0]);
	Yard.Wait(0.5f);
	Yard.Stand(1, FVector(9120.0, 0.0, 0.0), 180.f);
	Yard.P[1]->GetInteractionComponent()->Server_TryInteract(false);
	Yard.Wait(0.3f);
	if (TestTrue(TEXT("two carry the golden toilet"), ACaveOddity::HelpedBy(Yard.P[1]) == Toilet))
	{
		Yard.Press(1);
		TestTrue(TEXT("the helper lets go of his side, the other one keeps it"), !ACaveOddity::HelpedBy(Yard.P[1]) && ACaveOddity::CarriedBy(Yard.P[0]) == Toilet);
		Yard.Press(0);
		TestTrue(TEXT("and then he does too"), !Yard.P[0]->GetCarriedActor() && IsValid(Toilet));
	}

	// ---- 8. The box of the mine cart, in its hall
	ADailyCave* Cave = Yard.Spawn<ADailyCave>(FVector(0.0, 40000.0, 0.0));
	Yard.Wait(0.5f);
	ACaveHopper* Hopper = nullptr;
	for (TActorIterator<ACaveHopper> It(World); It; ++It)
	{
		Hopper = *It;
	}
	if (TestTrue(TEXT("a mine with a cart"), Cave && Hopper))
	{
		Hopper->Debug_Put(EHopperPlace::OnFloor, FVector(-60.0, -330.0, 0.0), 7, 2, 2);
		Yard.Wait(0.2f);
		FVector Middle, Half;
		Hopper->GetActorBounds(true, Middle, Half);
		for (int32 Side = 0; Side < 8 && Yard.P[0]->GetCarriedActor() != Hopper; ++Side)
		{
			const FVector Dir = FRotator(0.0, 45.0 * Side, 0.0).Vector();
			Yard.P[0]->TeleportTo(FVector(Middle.X, Middle.Y, Cave->GetActorLocation().Z + 100.0) - Dir * 135.0, Dir.Rotation(), false, true);
			Yard.PC[0]->SetControlRotation((Middle - Yard.P[0]->GetPawnViewLocation()).Rotation());
			Yard.Wait(0.4f);
			IInteractableInterface::Execute_Interact(Hopper, Yard.PC[0]);
		}
		Yard.Wait(0.5f);
		if (TestTrue(TEXT("he lifts the box"), Yard.P[0]->GetCarriedActor() == Hopper))
		{
			TestEqual(TEXT("the hint for it"), Carry(0)->GetDropHint(false), FString(TEXT("[Q] Yere At")));
			for (int32 Turn = 0; Turn < 8 && Yard.P[0]->GetCarriedActor() == Hopper; ++Turn)
			{
				Yard.P[0]->SetActorRotation(FRotator(0.f, 45.f * Turn, 0.f));
				Yard.Press(0);
				Yard.Wait(0.4f);
			}
			TestTrue(TEXT("the box stands on the floor with all that is in it"), !Yard.P[0]->GetCarriedActor() && Hopper->Where() == EHopperPlace::OnFloor && Hopper->Stone == 7 && Hopper->Finds.Num() == 2);
		}
	}
	return true;
}

#endif
