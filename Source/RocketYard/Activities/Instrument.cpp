#include "Activities/Instrument.h"
#include "Misc/PackageName.h"
#include "Activities/DormFixture.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYKeys.h"
#include "Core/RYLookTypes.h"
#include "Core/RYUseKeys.h"
#include "Engine/DataTable.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "Player/RYHandRig.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace InstrumentLocal
{
	/** Where the bağlama leans, in the space of the dorm's decoration (ADormFixture of the type Decor); from the cell model
	 *  (Tools/Blender/build_dorm_cell_decor_g47.py, cell 2) */
	const FTransform BaglamaHome(FRotator(10.6f, 0.f, 2.865f), FVector(-406.5, -358.0, 2.8));
	/** The box the look hits, in the bağlama's own space (its neck is +Z) */
	const FVector BaglamaBoxAt(0.0, 0.0, 52.0);
	const FVector BaglamaBox(14.0, 14.0, 56.0);

	/** In the arms as the others see it, from the middle of his body: the bowl before the right hip, the neck up to the left */
	const FVector ArmsAt(27.0, 24.0, -30.0);
	const FVector ArmsNeck(0.12, -0.93, 0.34);
	const FVector PianoEye(6.0, 0.0, 128.0);

	/** The keys of the keyboard and how many semitones over the lowest each one is: two rows, each with its sharps above */
	struct FNoteKey
	{
		FKey Key;
		int32 Note;
	};
	const TArray<FNoteKey>& NoteKeys()
	{
		static const TArray<FNoteKey> Keys = {
			{ EKeys::Z, 0 }, { EKeys::S, 1 }, { EKeys::X, 2 }, { EKeys::D, 3 }, { EKeys::C, 4 }, { EKeys::V, 5 }, { EKeys::G, 6 }, { EKeys::B, 7 }, { EKeys::H, 8 }, { EKeys::N, 9 },
			{ EKeys::J, 10 }, { EKeys::M, 11 }, { EKeys::Comma, 12 }, { EKeys::L, 13 }, { EKeys::Period, 14 }, { EKeys::Semicolon, 15 }, { EKeys::Slash, 16 },
			{ EKeys::Q, 12 }, { EKeys::Two, 13 }, { EKeys::W, 14 }, { EKeys::Three, 15 }, { EKeys::E, 16 }, { EKeys::R, 17 }, { EKeys::Five, 18 }, { EKeys::T, 19 }, { EKeys::Six, 20 },
			{ EKeys::Y, 21 }, { EKeys::Seven, 22 }, { EKeys::U, 23 }, { EKeys::I, 24 }, { EKeys::Nine, 25 }, { EKeys::O, 26 }, { EKeys::Zero, 27 }, { EKeys::P, 28 } };
		return Keys;
	}

	template <typename T>
	T* Load(const FString& Path)
	{
		return Cast<T>(StaticLoadObject(T::StaticClass(), nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
	}

	ACH_Prisoner* LocalPrisoner(const UWorld* World)
	{
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		return PC && PC->IsLocalController() ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	}

	/** The camera of his own view: a prisoner has a second one behind him */
	UCameraComponent* EyesOf(const ACH_Prisoner* Prisoner)
	{
		TInlineComponentArray<UCameraComponent*> Cameras(Prisoner);
		UCameraComponent* const* Found = Cameras.FindByPredicate([](const UCameraComponent* C) { return C->GetFName() == TEXT("FirstPersonCamera"); });
		return Found ? *Found : nullptr;
	}

	void Tell(const APawn* Who, const TCHAR* Text)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), ENotifySeverity::Info);
		}
	}
}

ARYInstrument::ARYInstrument()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(10.f);
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Root);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCanEverAffectNavigation(false);
	Body->SetCullDistance(4000.f);

	UseBox = CreateDefaultSubobject<UBoxComponent>(TEXT("UseBox"));
	UseBox->SetupAttachment(Root);
	UseBox->SetCollisionEnabled(ECollisionEnabled::NoCollision); // until it knows what it is
	UseBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	UseBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	UseBox->SetGenerateOverlapEvents(false);
	UseBox->SetCanEverAffectNavigation(false);

	SeatPoint = CreateDefaultSubobject<USceneComponent>(TEXT("SeatPoint"));
	SeatPoint->SetupAttachment(Root);

	auto MakeKeys = [this](const FName Name, const TCHAR* Path)
	{
		UInstancedStaticMeshComponent* Keys = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		Keys->SetupAttachment(Root);
		Keys->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Keys->SetCanEverAffectNavigation(false);
		Keys->SetCullDistance(3500.f);
		ConstructorHelpers::FObjectFinder<UStaticMesh> Mesh(Path);
		if (Mesh.Succeeded())
		{
			Keys->SetStaticMesh(Mesh.Object);
		}
		return Keys;
	};
	WhiteKeys = MakeKeys(TEXT("WhiteKeys"), TEXT("/Game/Art/Ships/Casino/SM_Casino_PianoKeyWhite.SM_Casino_PianoKeyWhite"));
	BlackKeys = MakeKeys(TEXT("BlackKeys"), TEXT("/Game/Art/Ships/Casino/SM_Casino_PianoKeyBlack.SM_Casino_PianoKeyBlack"));

	ConstructorHelpers::FObjectFinder<UStaticMesh> Baglama(TEXT("/Game/Art/DormIsland/SM_Dorm_Baglama.SM_Dorm_Baglama"));
	BaglamaMesh = Baglama.Succeeded() ? Baglama.Object : nullptr;

	Reach = CreateDefaultSubobject<USoundAttenuation>(TEXT("Reach"));
	Reach->Attenuation.bAttenuate = true;
	Reach->Attenuation.bSpatialize = true;
	Reach->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
	Reach->Attenuation.AttenuationShapeExtents = FVector(260.f, 0.f, 0.f);
	Reach->Attenuation.FalloffDistance = 2600.f;
}

void ARYInstrument::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARYInstrument, Kind);
	DOREPLIFETIME(ARYInstrument, Ship);
	DOREPLIFETIME(ARYInstrument, FitName);
	DOREPLIFETIME(ARYInstrument, Player);
}

void ARYInstrument::SpawnBaglama(UWorld* World)
{
	if (!World)
	{
		return;
	}
	for (TActorIterator<ADormFixture> It(World); It; ++It)
	{
		if (It->GetType() != EDormFixture::Decor)
		{
			continue;
		}
		const FTransform At = InstrumentLocal::BaglamaHome * It->GetActorTransform();
		if (ARYInstrument* Made = World->SpawnActorDeferred<ARYInstrument>(StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			Made->Kind = ERYInstrument::Baglama;
			Made->FinishSpawning(At);
		}
		return; // one bağlama in the dorm
	}
}

void ARYInstrument::SpawnPiano(AActor* InShip, FName InFit)
{
	UWorld* World = InShip ? InShip->GetWorld() : nullptr;
	if (!World || !InShip->HasAuthority())
	{
		return;
	}
	if (ARYInstrument* Made = World->SpawnActorDeferred<ARYInstrument>(StaticClass(), FTransform::Identity, InShip, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
	{
		Made->Kind = ERYInstrument::Piano;
		Made->Ship = InShip;
		Made->FitName = InFit;
		Made->FinishSpawning(FTransform::Identity);
	}
}

ARYInstrument* ARYInstrument::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<ARYInstrument>(Seat->GetOwner()) : nullptr;
}

ARYInstrument* ARYInstrument::PlayedBy(const ACH_Prisoner* Prisoner)
{
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	return Tactile ? Cast<ARYInstrument>(Tactile->GetActiveStation()) : nullptr;
}

FVector ARYInstrument::GetSeatEye()
{
	return InstrumentLocal::PianoEye;
}

void ARYInstrument::BeginPlay()
{
	Super::BeginPlay();
	Dress();
}

void ARYInstrument::OnRep_Kind()
{
	Dress();
}

void ARYInstrument::LoadSamples(const TCHAR* Name, int32 From, int32 To)
{
	Samples.Reset();
	for (int32 Note = From - 4; Note <= To + 4; ++Note) // whichever notes were recorded
	{
		const FString Asset = FString::Printf(TEXT("SFX_%s_%03d"), Name, Note);
		if (!FPackageName::DoesPackageExist(TEXT("/Game/Audio/Instruments/") + Asset))
		{
			continue; // silent until a real recording is there (the game has no computed sounds, G-345)
		}
		if (USoundBase* Sample = InstrumentLocal::Load<USoundBase>(FString::Printf(TEXT("/Game/Audio/Instruments/%s.%s"), *Asset, *Asset)))
		{
			Samples.Add(Note, Sample);
		}
	}
}

void ARYInstrument::Dress()
{
	if (Kind == ERYInstrument::Baglama)
	{
		Body->SetStaticMesh(BaglamaMesh);
		UseBox->SetRelativeLocation(InstrumentLocal::BaglamaBoxAt);
		UseBox->SetBoxExtent(InstrumentLocal::BaglamaBox);
		UseBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		WhiteKeys->SetVisibility(false);
		BlackKeys->SetVisibility(false);
		LoadSamples(TEXT("Baglama"), BaglamaFirstNote, BaglamaFirstNote + NumNotes - 1);
	}
	else
	{
		Body->SetStaticMesh(nullptr);
	}
}

bool ARYInstrument::GoAboard()
{
	if (Kind != ERYInstrument::Piano || Fit)
	{
		return true;
	}
	Voyage = IsValid(Ship) ? Ship->FindComponentByClass<UCOMP_BoatVoyage>() : nullptr;
	if (!Voyage || Voyage->GetNumBoatActors() == 0 || !Voyage->ShipFitsTable || FitName.IsNone())
	{
		return false; // a client: the ship has not said yet which one it is
	}
	const FRYShipFitRow* Row = Voyage->ShipFitsTable->FindRow<FRYShipFitRow>(FitName, TEXT("Instrument"), false);
	if (!Row || Row->PianoKeys.Num() == 0)
	{
		return false;
	}
	Fit = Row;
	const FVector Hull = Voyage->GetLeadBoatActor()->GetActorScale3D(); // the table is in the ship's own size, this actor is not scaled with it
	SeatPoint->SetRelativeLocationAndRotation(FVector(Fit->PianoSeat) * Hull, FRotator(0.f, Fit->PianoSeat.W, 0.f));

	// The keys lie in the row's order; the box that is looked at lies over all of them and reaches down to the stool
	FBox Over(ForceInit);
	const FQuat Lie(FRotator(0.f, Fit->PianoKeysYaw, 0.f));
	KeysShown.Reset();
	WhiteKeys->ClearInstances();
	BlackKeys->ClearInstances();
	for (const FVector4& Key : Fit->PianoKeys)
	{
		FKeyShown& Shown = KeysShown.AddDefaulted_GetRef();
		Shown.bBlack = Key.W > 0.5;
		Shown.Up = FTransform(Lie, FVector(Key) * Hull);
		Shown.Instance = (Shown.bBlack ? BlackKeys : WhiteKeys)->AddInstance(Shown.Up);
		Over += FVector(Key) * Hull;
	}
	Over += FVector(Fit->PianoSeat) * Hull + FVector(0.0, 0.0, 50.0);
	UseBox->SetRelativeLocationAndRotation(Over.GetCenter(), FRotator::ZeroRotator);
	UseBox->SetBoxExtent(Over.GetExtent() + FVector(14.0, 14.0, 18.0));
	UseBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);

	// The keyboard's keys go onto the middle of the piano's own: the lowest one is a C
	const int32 Lowest = Fit->PianoFirstNote;
	const int32 Highest = Lowest + Fit->PianoKeys.Num() - 1;
	int32 First = FMath::Clamp(PianoFirstNote, Lowest, FMath::Max(Lowest, Highest - NumNotes + 1));
	First += (12 - First % 12) % 12;
	while (First + NumNotes - 1 > Highest && First - 12 >= Lowest)
	{
		First -= 12;
	}
	PianoFirstNote = First;
	LoadSamples(TEXT("Piano"), First, First + NumNotes - 1);
	Voyage->AddPassenger(this, FTransform::Identity); // its origin is the hull's
	return true;
}

int32 ARYInstrument::FirstNote() const
{
	return Kind == ERYInstrument::Piano ? PianoFirstNote : BaglamaFirstNote;
}

FVector ARYInstrument::TactileAnchor() const
{
	if (Kind == ERYInstrument::Piano)
	{
		return SeatPoint->GetComponentLocation();
	}
	return IsValid(Player) ? Player->GetActorLocation() : GetActorLocation(); // it is in his arms
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void ARYInstrument::Interact_Implementation(AController* Interactor)
{
	// Who: the body of the one who pressed the key, on his feet, hands free, nobody else at it. How far: the server's own look hit this
	// thing (Server_TryInteract). How often: once somebody plays, nobody else gets it; the session keeps the rest.
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!HasAuthority() || !Tactile || Prisoner->IsTased() || Prisoner->IsHandsUp())
	{
		return;
	}
	if (Player == Prisoner)
	{
		Tactile->ServerEndSession(ERYTactileEndReason::Cancelled);
		return;
	}
	if (IsValid(Player))
	{
		InstrumentLocal::Tell(Prisoner, Kind == ERYInstrument::Piano ? TEXT("Piyanoda başkası var.") : TEXT("Bağlama başkasında."));
		return;
	}
	if (Prisoner->IsSeated() || Prisoner->GetCarriedActor() || Prisoner->GetHeldFloppingFish() || Tactile->GetActiveStation())
	{
		return;
	}
	if (Kind == ERYInstrument::Piano)
	{
		if (!Fit || !Voyage || !Voyage->IsDocked())
		{
			return;
		}
		Prisoner->SitInSeat(SeatPoint, ERYSeatPose::Stool);
		if (Prisoner->GetSeat() != SeatPoint)
		{
			return;
		}
	}
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	Player = Prisoner;
	if (!Tactile->ServerBeginSession(this))
	{
		Free(Prisoner);
		return;
	}
	OnRep_Player();
	ForceNetUpdate();
}

void ARYInstrument::Free(ACH_Prisoner* Prisoner)
{
	if (Player != Prisoner)
	{
		return;
	}
	Player = nullptr;
	if (IsValid(Prisoner) && Prisoner->GetSeat() == SeatPoint)
	{
		const FTransform Seat = SeatPoint->GetComponentTransform();
		Prisoner->LeaveSeat();
		// Behind the stool, where he came from; beside it when something stands there
		const float HalfHeight = Prisoner->GetDefaultHalfHeight();
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(InstrumentStandUp), false, Prisoner);
		const FCollisionShape Shape = FCollisionShape::MakeCapsule(34.f, HalfHeight);
		for (const FVector2D& Spot : { FVector2D(-68.0, 0.0), FVector2D(-60.0, 45.0), FVector2D(-60.0, -45.0), FVector2D(0.0, 80.0), FVector2D(0.0, -80.0), FVector2D(-100.0, 0.0) })
		{
			const FVector Loc = Seat.TransformPositionNoScale(FVector(Spot.X, Spot.Y, HalfHeight + 4.0));
			if (!GetWorld()->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params)
				&& Prisoner->TeleportTo(Loc, FRotator(0.f, Seat.Rotator().Yaw, 0.f), false, true))
			{
				break;
			}
		}
		if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		Prisoner->ForceNetUpdate();
	}
	OnRep_Player();
	ForceNetUpdate();
}

void ARYInstrument::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	Free(Prisoner ? Prisoner : Player.Get()); // no body any more: he left the game with it in his arms
}

void ARYInstrument::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	// Who, how far and how often: the session has checked them (URYTactileComponent::Server_StationChoice). Here: is it a note at all
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!Prisoner || Prisoner != Player || Choice < 0 || Choice >= NumNotes)
	{
		return;
	}
	Multicast_Note(static_cast<uint8>(Choice));
	const double Now = GetWorld()->GetTimeSeconds();
	if (Kind == ERYInstrument::Baglama && Now >= NextGesture)
	{
		NextGesture = Now + 0.45;
		Prisoner->GetInteractionComponent()->Multicast_PlayReachAnim(ERYHandGesture::Push, true); // the hand that strums
	}
}

// =====================================================================================================================
// Every machine
// =====================================================================================================================

void ARYInstrument::Multicast_Note_Implementation(uint8 Note)
{
	const ACH_Prisoner* Local = InstrumentLocal::LocalPrisoner(GetWorld());
	if (Local && Local == Player && Local->IsLocallyControlled())
	{
		return; // he heard it when he pressed the key
	}
	Sound(Note);
}

void ARYInstrument::Sound(int32 Note)
{
	if (Note < 0 || Note >= NumNotes || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	++NotesHeard;
	const int32 Midi = FirstNote() + Note;
	int32 Near = MIN_int32 / 2;
	for (const TPair<int32, TObjectPtr<USoundBase>>& Recorded : Samples)
	{
		if (FMath::Abs(Recorded.Key - Midi) < FMath::Abs(Near - Midi))
		{
			Near = Recorded.Key; // the nearest recording, played a little faster or slower
		}
	}
	const TObjectPtr<USoundBase>* Sample = Samples.Find(Near);
	const FVector At = Kind == ERYInstrument::Piano ? UseBox->GetComponentLocation() : Body->GetComponentLocation();
	if (Sample && *Sample)
	{
		UGameplayStatics::PlaySoundAtLocation(this, *Sample, At, Volume, FMath::Pow(2.f, (Midi - Near) / 12.f), 0.f, Reach);
	}
	Strum = 1.f;
	if (Kind == ERYInstrument::Piano && Fit)
	{
		const int32 Key = Midi - Fit->PianoFirstNote;
		if (KeysShown.IsValidIndex(Key))
		{
			KeysShown[Key].DownAt = GetWorld()->GetTimeSeconds();
		}
	}
}

void ARYInstrument::LocalPlay(int32 Note)
{
	ACH_Prisoner* Prisoner = InstrumentLocal::LocalPrisoner(GetWorld());
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!Tactile || Tactile->GetActiveStation() != this || Note < 0 || Note >= NumNotes)
	{
		return;
	}
	Sound(Note);
	Tactile->LocalSendChoice(this, Note);
	const int32 Side = Note < 12 ? FRYHandRig::Left : FRYHandRig::Right;
	HandNote[Side] = Note;
	HandDown[Side] = 1.f;
}

bool ARYInstrument::HandleKey(const APlayerController* PC, const FKey& Key, EInputEvent Event)
{
	const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	ARYInstrument* Played = PlayedBy(Prisoner);
	static const TSet<FKey> Games = { EKeys::Escape, EKeys::Tilde, EKeys::Enter, EKeys::F1, EKeys::F2, EKeys::F3, EKeys::F4, EKeys::F5, EKeys::F6, EKeys::F7, EKeys::F8, EKeys::F9,
		EKeys::F10, EKeys::F11, EKeys::F12 };
	if (!Played || Event == IE_Released || Key.IsMouseButton() || Key.IsAxis1D() || Key.IsAxis2D() || Key.IsAxis3D() || Key.IsGamepadKey() || Games.Contains(Key))
	{
		return false; // the mouse looks around, Esc ends it as everywhere; a key that was down before he began has to come up again
	}
	if (RYKeys::Meant(Key) == RYUseKeys::KeyOf(ERYUse::Ride))
	{
		if (Event == IE_Pressed)
		{
			Prisoner->GetTactileComponent()->LocalRequestEnd();
		}
		return true;
	}
	if (Event == IE_Pressed)
	{
		for (const InstrumentLocal::FNoteKey& NoteKey : InstrumentLocal::NoteKeys())
		{
			if (NoteKey.Key == Key)
			{
				Played->LocalPlay(NoteKey.Note);
				break;
			}
		}
	}
	return true; // while he plays, no key does what it does elsewhere
}

void ARYInstrument::OnRep_Player()
{
	PlaceBody();
}

void ARYInstrument::PlaceBody()
{
	if (Kind != ERYInstrument::Baglama)
	{
		return;
	}
	ACH_Prisoner* Holder = IsValid(Player) ? Player.Get() : nullptr;
	BodyOn = Holder;
	const FAttachmentTransformRules Snap(EAttachmentRule::SnapToTarget, EAttachmentRule::SnapToTarget, EAttachmentRule::KeepWorld, false);
	if (!Holder)
	{
		Body->AttachToComponent(Root, Snap);
		Body->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
		UseBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		return;
	}
	UseBox->SetCollisionEnabled(ECollisionEnabled::NoCollision); // nobody takes it out of his arms
	UCameraComponent* Camera = Holder->IsLocallyControlled() ? InstrumentLocal::EyesOf(Holder) : nullptr;
	if (Camera)
	{
		Body->AttachToComponent(Camera, Snap);
		Body->SetRelativeLocationAndRotation(ViewAt, FRotationMatrix::MakeFromZX(ViewNeck.GetSafeNormal(), ViewFace).Rotator());
	}
	else
	{
		Body->AttachToComponent(Holder->GetRootComponent(), Snap);
		Body->SetRelativeLocationAndRotation(InstrumentLocal::ArmsAt, FRotationMatrix::MakeFromZX(InstrumentLocal::ArmsNeck.GetSafeNormal(), FVector::ForwardVector).Rotator());
	}
}

void ARYInstrument::ShowHands(float DeltaSeconds)
{
	const ACH_Prisoner* Prisoner = IsValid(Player) && Player->IsLocallyControlled() && !Player->IsThirdPerson() ? Player.Get() : nullptr;
	URYFirstPersonHands* Hands = Prisoner ? Prisoner->GetFirstPersonHands() : nullptr;
	const UCameraComponent* Eyes = Prisoner ? InstrumentLocal::EyesOf(Prisoner) : nullptr;
	if (!Hands || !Eyes)
	{
		return;
	}
	if (Kind == ERYInstrument::Baglama)
	{
		// The neck lies in the left hand, its thumb towards the pegs; the right one goes over the strings and back with every note
		const FTransform In(FRotationMatrix::MakeFromZX(ViewNeck.GetSafeNormal(), ViewFace).ToQuat(), ViewAt);
		const FVector Neck = In.GetUnitAxis(EAxis::Z), Face = In.GetUnitAxis(EAxis::X);
		const FVector Fret(0.0, 0.0, 1.1 * (HandNote[FRYHandRig::Right] % 12 - 6)); // higher notes nearer to the bowl
		Hands->HoldSmall(FRYHandRig::Left, ERYHandPose::Bar3, FTransform(FRotationMatrix::MakeFromZX(Neck, Face).ToQuat(), In.TransformPosition(NeckHand - Fret)), true);
		Hands->HoldSmall(FRYHandRig::Right, ERYHandPose::Pinch, FTransform(FRotationMatrix::MakeFromZX(Neck, -Face).ToQuat(),
			In.TransformPosition(StringHand + FVector(0.0, 5.0 * FMath::Sin(Strum * PI), 0.0))), true);
		return;
	}
	if (!Fit || KeysShown.Num() == 0)
	{
		return;
	}
	const FTransform View = Eyes->GetComponentTransform();
	const FTransform Hull = GetActorTransform();
	for (int32 Side = 0; Side < 2; ++Side)
	{
		HandDown[Side] = FMath::Max(0.f, HandDown[Side] - DeltaSeconds * 6.f);
		HandKey[Side] = FMath::FInterpTo(HandKey[Side], static_cast<double>(HandNote[Side]), DeltaSeconds, 14.f);
		const double Key = FMath::Clamp(HandKey[Side] + PianoFirstNote - Fit->PianoFirstNote, 0.0, KeysShown.Num() - 1.0);
		const int32 Low = FMath::FloorToInt(Key);
		FVector At = FMath::Lerp(KeysShown[Low].Up.GetLocation(), KeysShown[FMath::Min(Low + 1, KeysShown.Num() - 1)].Up.GetLocation(), Key - Low);
		const FVector ToHim = FRotator(0.f, Fit->PianoKeysYaw, 0.f).RotateVector(FVector::ForwardVector);
		const FVector HisRight = FRotator(0.f, Fit->PianoSeat.W, 0.f).RotateVector(FVector::RightVector);
		At.Z = KeysShown[Low].bBlack ? At.Z - 1.3 : At.Z;
		At += HisRight * (Side == FRYHandRig::Left ? -4.0 : 4.0); // the thumbs do not go through each other
		At += ToHim * KeyHand.X + FVector(0.0, 0.0, KeyHand.Y - 1.5 * HandDown[Side]);
		const FVector Thumb = View.InverseTransformVectorNoScale(Hull.TransformVectorNoScale(Side == FRYHandRig::Left ? HisRight : -HisRight));
		const FVector Palm = View.InverseTransformVectorNoScale(FVector::DownVector);
		const double Mirror = Side == FRYHandRig::Left ? 1.0 : -1.0;
		const FRotator Own(KeyHandTurn.Pitch, KeyHandTurn.Yaw * Mirror, KeyHandTurn.Roll * Mirror);
		Hands->HoldSmall(Side, ERYHandPose::Claw, FTransform(FRotationMatrix::MakeFromXZ(Palm, Thumb).ToQuat() * Own.Quaternion(), View.InverseTransformPositionNoScale(Hull.TransformPositionNoScale(At))), true);
	}
}

void ARYInstrument::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!GoAboard())
	{
		return;
	}
	if (HasAuthority() && Player && (!IsValid(Player) || PlayedBy(Player) != this))
	{
		Free(Player); // the session ended without telling (he left the game)
	}
	if (HasAuthority() && IsValid(Player) && Kind == ERYInstrument::Piano && Voyage && !Voyage->IsDocked())
	{
		Player->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Interrupted); // nobody sails away at the piano
	}
	if (BodyOn.Get() != (IsValid(Player) ? Player.Get() : nullptr))
	{
		PlaceBody();
	}
	Strum = FMath::Max(0.f, Strum - DeltaSeconds * 5.f);
	ShowHands(DeltaSeconds);
	if (Kind == ERYInstrument::Baglama && BodyOn.IsValid())
	{
		// A nod with every note, so that who watches sees it is played
		const bool bOwnView = Body->GetAttachParent() && Body->GetAttachParent()->IsA<UCameraComponent>();
		const FVector At = bOwnView ? ViewAt : InstrumentLocal::ArmsAt;
		Body->SetRelativeLocation(At + FVector(0.0, 0.0, -1.2 * FMath::Sin(Strum * PI)));
	}
	if (Kind == ERYInstrument::Piano)
	{
		const double Now = GetWorld()->GetTimeSeconds();
		bool bWhite = false, bBlack = false;
		for (FKeyShown& Key : KeysShown)
		{
			const bool bDown = Now - Key.DownAt < KeyDownSeconds;
			if (bDown == Key.bDown)
			{
				continue;
			}
			Key.bDown = bDown;
			FTransform Pose = Key.Up;
			if (bDown)
			{
				Pose.SetRotation(Key.Up.GetRotation() * FQuat(FRotator(-KeyDownDegrees, 0.f, 0.f)));
			}
			(Key.bBlack ? BlackKeys : WhiteKeys)->UpdateInstanceTransform(Key.Instance, Pose, false, false, true);
			(Key.bBlack ? bBlack : bWhite) = true;
		}
		if (bWhite)
		{
			WhiteKeys->MarkRenderStateDirty();
		}
		if (bBlack)
		{
			BlackKeys->MarkRenderStateDirty();
		}
	}
}

// =====================================================================================================================
// What is said about it
// =====================================================================================================================

ERYUse ARYInstrument::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return Kind == ERYInstrument::Piano ? ERYUse::Ride : ERYUse::Take;
}

ERYHandGesture ARYInstrument::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return Kind == ERYInstrument::Piano ? ERYHandGesture::None : ERYHandGesture::Grab;
}

bool ARYInstrument::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	OutPlace = UseBox->GetComponentLocation() + FVector(0.0, 0.0, Kind == ERYInstrument::Piano ? 20.0 : 0.0);
	return true;
}

FText ARYInstrument::GetInteractPrompt_Implementation() const
{
	if (IsValid(Player))
	{
		return FText::FromString(Kind == ERYInstrument::Piano ? TEXT("Piyanoda Başkası Var") : TEXT("Bağlama Başkasında"));
	}
	if (Kind == ERYInstrument::Piano)
	{
		return Voyage && Voyage->IsDocked() ? RYUseKeys::Line(ERYUse::Ride, TEXT("Piyano Çal")) : FText::GetEmpty();
	}
	return RYUseKeys::Line(ERYUse::Take, TEXT("Bağlamayı Al ve Çal"));
}

bool ARYInstrument::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	Out.Title = Kind == ERYInstrument::Piano ? INVTEXT("PİYANO") : INVTEXT("BAĞLAMA");
	Out.bThin = true;
	Out.Status = INVTEXT("Harf tuşları notalardır");
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("Z X C V B N M"), INVTEXT("Kalın sesler")));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("Q W E R T Y U I O P"), INVTEXT("İnce sesler")));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("S D G H J · 2 3 5 6 7 9 0"), INVTEXT("Ara sesler")));
	Out.Controls.Add(FRYTactileHudControl(FText::FromString(RYUseKeys::KeyOf(ERYUse::Ride).GetFName().ToString()), Kind == ERYInstrument::Piano ? INVTEXT("Kalk") : INVTEXT("Bırak")));
	return true;
}
