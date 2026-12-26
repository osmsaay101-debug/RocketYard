#include "Player/COMP_Avatar.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Animation/MorphTarget.h"
#include "AnimationRuntime.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"
#include "Net/VoiceConfig.h"
#include "Player/RYFirstPersonHands.h"
#include "UObject/UObjectIterator.h"

DEFINE_LOG_CATEGORY_STATIC(LogRYAvatar, Log, All); // -LogCmds="LogRYAvatar Verbose": who is dressed when

namespace RYAvatarWear
{
	/** Height: the whole model, joints and all, so nothing slides on the ground or over a joint */
	constexpr float HeightStep = 0.06f;

	/** Small things are not drawn from further away than they can be made out (cm; 0 = always) */
	constexpr float CullAt[FRYAvatar::NumSlots] = { 0.f, 1800.f, 0.f, 2500.f, 2500.f, 0.f, 0.f, 0.f, 0.f, 3500.f, 4000.f };

	constexpr float BlinkSeconds = 0.16f;
	constexpr float RestTick = 0.1f;

	/** G-167: the shapes a face moves for its moods, all of them morph targets of the body */
	enum EFace { MouthOpen, MouthCurve, MouthWide, LidTop, LidLow, LidTilt, BrowUp, BrowTilt, MouthSide, BrowOne, LookX, LookY, NumFaces };
	const TCHAR* const FaceNames[NumFaces] = { TEXT("MouthOpen"), TEXT("MouthCurve"), TEXT("MouthWide"), TEXT("LidTop"), TEXT("LidLow"), TEXT("LidTilt"), TEXT("BrowUp"), TEXT("BrowTilt"),
		TEXT("MouthSide"), TEXT("BrowOne"), TEXT("LookX"), TEXT("LookY") };
	/** The slider under each (Num: none) */
	constexpr ERYAvatarShape FaceSliders[NumFaces] = { ERYAvatarShape::Num, ERYAvatarShape::MouthCurve, ERYAvatarShape::MouthWide, ERYAvatarShape::LidTop, ERYAvatarShape::LidLow, ERYAvatarShape::LidTilt,
		ERYAvatarShape::BrowUp, ERYAvatarShape::BrowTilt, ERYAvatarShape::MouthSide, ERYAvatarShape::BrowOne, ERYAvatarShape::Num, ERYAvatarShape::Num };
	/** What each mood adds; the last number: how much of his own crooked grin and raised eyebrow stays */
	struct FMoodFace { float Add[MouthSide]; float Own; };
	constexpr FMoodFace MoodFaces[static_cast<int32>(ERYAvatarMood::Num)] = {
		//  open   curve   wide  lidtop  lidlow   tilt  browup browtilt   own
		{ { 0.f,   0.f,   0.f,   0.f,   0.f,   0.f,   0.f,   0.f }, 1.f },		// Calm
		{ { .16f,  .85f,  .35f,  0.f,   .50f, -.20f,  .45f, -.30f }, 1.f },		// Smile
		{ { 1.f,   1.f,   .45f, -.10f,  .95f, -.35f,  1.f,  -.85f }, .5f },		// Laugh
		{ { 1.f,  -.70f, -1.2f, -1.1f, -.85f, -.30f,  1.35f, -1.15f }, 0.f },	// Shock
		{ { .42f, -1.1f,  .10f,  .25f,  .25f,  .60f, -.75f,  1.3f }, .4f },		// Angry
		{ { .26f, -.50f,  .55f,  .45f,  .80f,  .40f, -.55f,  .90f }, .2f },		// Strain
		{ { .38f, -.50f, -.30f,  .85f,  .20f, -.70f,  .60f, -1.f }, 1.f },		// Dizzy
		{ { .10f,  0.f,  -.20f,  0.f,   0.f,   0.f,   .15f,  0.f }, .3f },		// Sleep: and the lids shut
		{ { .06f,  0.f,  -1.1f,  .40f,  .20f,  0.f,   .20f,  0.f }, .3f },		// Puff
	};
	/** From further away than this nobody sees a face move; from nearer than that he looks back (cm) */
	constexpr double FaceRange = 1500.0, GazeRange = 450.0;
	/** Between his eyes in the body's rest pose (component space, cm); one LookX / LookY turns them this far (avatar_look_g167.py, _look) */
	const FVector BetweenEyes(3.25, 11.4, 141.0);
	constexpr float LookTurn = 14.f;

	/** The bald head against the one the lamp was made for. G-167: with the smaller head, avatar_look_g167.py: bend */
	const FVector HeadRoot(3.25, -6.2, 119.5);
	constexpr float HeadBy = 0.88f;
	const FVector LampMiddle(0.0, -2.0, 144.5);
	const FVector LampOnHead = HeadRoot + (LampMiddle + FVector(5.56, -1.53, 1.42) - HeadRoot) * HeadBy - LampMiddle;
	constexpr float LampSize = 1.12f * HeadBy;
	/** Without a hat and without hair the strap comes down to the forehead */
	const FVector LampOnBald(0.0, -0.5, -7.0);
	constexpr float LampSizeOnBald = 1.02f;
	/** HeadSize grows the head about this point by so much, HeadWide mostly sideways (avatar_kit_g161.py: w_headsize, w_headwide) */
	const FVector HeadMiddle = HeadRoot + (FVector(3.25, -6.2, 121.5) - HeadRoot) * HeadBy;
	constexpr float HeadGrows = 0.12f, HeadWidens = 0.05f;

	/** The skin the older arms were painted for (M_Character_G50) */
	const FLinearColor OldTone(0.56f, 0.50f, 0.465f);

	USkeletalMesh* Load(const TCHAR* Name, TWeakObjectPtr<USkeletalMesh>& Kept)
	{
		if (!Kept.IsValid())
		{
			const FString Package = FString(TEXT("/Game/Art/Characters/Avatar/")) + Name;
			Kept = FPackageName::DoesPackageExist(Package) ? LoadObject<USkeletalMesh>(nullptr, *(Package + TEXT(".") + Name)) : nullptr;
		}
		return Kept.Get();
	}

	/** The morph targets of a look, by name: the parts and the own arms have the ones that reach them */
	TArray<TPair<FName, float>, TInlineAllocator<32>> Shapes(const FRYAvatar& Look)
	{
		static const FName Names[FRYAvatar::NumShapes] = { NAME_None, TEXT("Bulk"), TEXT("Belly"), NAME_None, TEXT("HeadSize"), TEXT("HeadWide"), TEXT("Jaw"), TEXT("Cheeks"),
			TEXT("EyeSize"), TEXT("EyeGap"), TEXT("LidTop"), TEXT("LidTilt"), TEXT("BrowUp"), TEXT("BrowTilt"), TEXT("BrowThick"), TEXT("NoseSize"), TEXT("NoseWide"),
			TEXT("NoseLong"), TEXT("NoseHook"), TEXT("NoseUp"), TEXT("MouthWide"), TEXT("MouthCurve"), TEXT("LipThick"), TEXT("EarSize"), TEXT("EarOut"), TEXT("MouthSide"), TEXT("BrowOne"), TEXT("LidLow") };
		static const FName Fat(TEXT("Fat")), Thin(TEXT("Thin")), UnderHat(TEXT("UnderHat")), OverCoat(TEXT("OverCoat")), UnderSleeve(TEXT("UnderSleeve"));
		TArray<TPair<FName, float>, TInlineAllocator<32>> Out;
		const float Weight = Look.Shape(ERYAvatarShape::Weight);
		Out.Emplace(Fat, FMath::Max(0.f, Weight));
		Out.Emplace(Thin, FMath::Max(0.f, -Weight));
		for (int32 i = 0; i < FRYAvatar::NumShapes; ++i)
		{
			if (!Names[i].IsNone())
			{
				Out.Emplace(Names[i], Look.Shape(static_cast<ERYAvatarShape>(i)));
			}
		}
		const FRYAvatarPartRow* Hat = FRYAvatarTables::Part(ERYAvatarSlot::Hat, Look.Part(ERYAvatarSlot::Hat));
		const FRYAvatarPartRow* Top = FRYAvatarTables::Part(ERYAvatarSlot::Top, Look.Part(ERYAvatarSlot::Top));
		Out.Emplace(UnderHat, Hat ? Hat->UnderHat : 0.f);
		Out.Emplace(OverCoat, Top ? Top->OverCoat : 0.f);
		Out.Emplace(UnderSleeve, Top ? Top->UnderSleeve : 0.f);
		return Out;
	}
}

using namespace RYAvatarWear;

UCOMP_Avatar::UCOMP_Avatar()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickInterval = RestTick;
	PrimaryComponentTick.TickGroup = TG_PrePhysics;
	static_assert(NumFace == NumFaces, "EFace");
	for (float& It : Put)
	{
		It = MAX_flt; // nothing yet
	}
}

USkeletalMesh* UCOMP_Avatar::BodyMesh()
{
	static TWeakObjectPtr<USkeletalMesh> Kept;
	return Load(TEXT("SK_Av_Body"), Kept);
}

USkeletalMesh* UCOMP_Avatar::OwnArmsMesh()
{
	static TWeakObjectPtr<USkeletalMesh> Kept;
	return Load(TEXT("SK_Av_FPArms"), Kept);
}

void UCOMP_Avatar::SetLeader(USkeletalMeshComponent* InLeader, bool bInAtOnce)
{
	bAtOnce = bInAtOnce;
	if (Leader != InLeader)
	{
		Leader = InLeader;
		LeaderScale = Leader ? Leader->GetRelativeScale3D() : FVector::OneVector;
		Talker = Leader && Leader->GetOwner() ? Leader->GetOwner()->FindComponentByClass<UVOIPTalker>() : nullptr;
	}
}

void UCOMP_Avatar::SetOwnHands(URYFirstPersonHands* InHands)
{
	if (OwnHands != InHands)
	{
		OwnHands = InHands;
		if (OwnHands && Look.bSet && !bUnseen)
		{
			DressHands(); // his controller came after the clothes
		}
	}
}

UCOMP_Avatar* UCOMP_Avatar::Of(const USkeletalMeshComponent* Leader)
{
	if (const AActor* Owner = Leader ? Leader->GetOwner() : nullptr)
	{
		for (UActorComponent* It : Owner->GetComponents())
		{
			UCOMP_Avatar* Avatar = Cast<UCOMP_Avatar>(It);
			if (Avatar && Avatar->Leader == Leader)
			{
				return Avatar;
			}
		}
	}
	return nullptr;
}

UCOMP_Avatar* UCOMP_Avatar::Dress(USkeletalMeshComponent* Leader, FName Preset, bool bInAtOnce)
{
	const FRYAvatar Look = FRYAvatarTables::Preset(Preset);
	if (!Leader || !Leader->GetOwner() || !Look.bSet || !BodyMesh())
	{
		return nullptr;
	}
	UCOMP_Avatar* Avatar = Of(Leader);
	if (!Avatar)
	{
		Avatar = NewObject<UCOMP_Avatar>(Leader->GetOwner(), NAME_None, RF_Transient);
		Avatar->SetLeader(Leader, bInAtOnce);
		Avatar->RegisterComponent();
	}
	Avatar->bAtOnce = bInAtOnce;
	Avatar->Wear(Look);
	return Avatar;
}

const FRYAvatarPartRow* UCOMP_Avatar::RowOf(ERYAvatarSlot Slot) const
{
	if (Slot == ERYAvatarSlot::Hair)
	{
		const FRYAvatarPartRow* Hat = FRYAvatarTables::Part(ERYAvatarSlot::Hat, Look.Part(ERYAvatarSlot::Hat));
		if (Hat && Hat->bHidesHair)
		{
			return nullptr;
		}
	}
	return FRYAvatarTables::Part(Slot, Look.Part(Slot));
}

bool UCOMP_Avatar::Wear(const FRYAvatar& InLook)
{
	USkeletalMesh* Body = InLook.bSet ? BodyMesh() : nullptr;
	if (!Leader || !Body)
	{
		return false;
	}
	const bool bNewBody = Leader->GetSkeletalMeshAsset() != Body;
	if (bNewBody)
	{
		Leader->EmptyOverrideMaterials();
		Leader->SetSkeletalMesh(Body); // the same skeleton: the anim graph starts again on the new body
	}
	else if (Look == InLook)
	{
		return true;
	}
	Look = InLook;
	Leader->SetRelativeScale3D(LeaderScale * (1.f + HeightStep * Look.Shape(ERYAvatarShape::Height)));
	// the bounds come from the skeleton, which knows nothing of the belly
	Leader->SetBoundsScale(1.f + 0.15f * FMath::Max3(Look.Shape(ERYAvatarShape::Weight), Look.Shape(ERYAvatarShape::Bulk), Look.Shape(ERYAvatarShape::Belly)));

	// Old clothes stay on until the new ones are here, and nobody is seen before his first ones: the body alone has no trunk
	TArray<FSoftObjectPath> Missing;
	for (int32 i = 0; i < FRYAvatar::NumSlots; ++i)
	{
		const FRYAvatarPartRow* Row = RowOf(static_cast<ERYAvatarSlot>(i));
		if (Row && Row->Mesh.IsPending())
		{
			Missing.Add(Row->Mesh.ToSoftObjectPath());
		}
		if (Row && OwnHands && Row->OwnSleeves.IsPending())
		{
			Missing.Add(Row->OwnSleeves.ToSoftObjectPath());
		}
	}
	if (Loading.IsValid())
	{
		Loading->CancelHandle();
		Loading.Reset();
	}
	const UWorld* World = GetWorld();
	if (Missing.Num() > 0 && !bAtOnce && World && World->IsGameWorld())
	{
		ApplyShapes(); // the body does not wait
		Paint(Leader, ERYAvatarSlot::Num);
		if (bNewBody && !bUnseen && Leader->GetVisibleFlag())
		{
			bUnseen = true;
			Leader->SetVisibility(false);
			UE_LOG(LogRYAvatar, Verbose, TEXT("%s waits for %d parts"), *GetNameSafe(GetOwner()), Missing.Num());
		}
		Loading = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Missing), FStreamableDelegate::CreateUObject(this, &UCOMP_Avatar::PutOn));
	}
	else
	{
		PutOn();
	}
	return true;
}

void UCOMP_Avatar::PutOn()
{
	// G-176: the meshes may arrive when the match is over and its world is being cleaned up
	if (const UWorld* World = GetWorld(); !World || World->bIsTearingDown || !World->bIsWorldInitialized)
	{
		return;
	}
	if (!Leader || !Leader->GetOwner())
	{
		return;
	}
	for (int32 i = 0; i < FRYAvatar::NumSlots; ++i)
	{
		const ERYAvatarSlot Slot = static_cast<ERYAvatarSlot>(i);
		const FRYAvatarPartRow* Row = RowOf(Slot);
		USkeletalMesh* Mesh = Row ? Row->Mesh.LoadSynchronous() : nullptr;
		if (!Mesh)
		{
			if (Parts[i])
			{
				Parts[i]->DestroyComponent();
				Parts[i] = nullptr;
			}
			continue;
		}
		if (!Parts[i])
		{
			USkeletalMeshComponent* Part = NewObject<USkeletalMeshComponent>(Leader->GetOwner(), NAME_None, RF_Transient);
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetGenerateOverlapEvents(false);
			Part->SetCanEverAffectNavigation(false);
			Part->bForceMipStreaming = Leader->bForceMipStreaming;
			Part->bUseBoundsFromLeaderPoseComponent = true;
			Part->bReceivesDecals = Leader->bReceivesDecals;
			Part->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
			const float Far = Leader->LDMaxDrawDistance; // 0: from anywhere
			Part->SetCullDistance(CullAt[i] > 0.f && Far > 0.f ? FMath::Min(CullAt[i], Far) : FMath::Max(CullAt[i], Far));
			Part->SetupAttachment(Leader);
			Part->RegisterComponent();
			Parts[i] = Part;
		}
		USkeletalMeshComponent* Part = Parts[i];
		if (Part->GetSkeletalMeshAsset() != Mesh)
		{
			Part->EmptyOverrideMaterials();
			Part->SetSkeletalMesh(Mesh);
		}
		Part->SetCastShadow(Row->bCastShadow);
		Part->SetLeaderPoseComponent(Leader, true);
		Paint(Part, Slot);
	}
	Paint(Leader, ERYAvatarSlot::Num);
	ApplyShapes();
	if (bUnseen)
	{
		bUnseen = false;
		Leader->SetVisibility(true);
	}
	SyncWithLeader();
	DressHands();
	if (Leader->bForceMipStreaming)
	{
		Sharpen(30.f);
	}
	UE_LOG(LogRYAvatar, Verbose, TEXT("%s is dressed, seen: %d"), *GetNameSafe(GetOwner()), Leader->GetVisibleFlag());
	OnDressed.Broadcast();
}

void UCOMP_Avatar::Sharpen(float Seconds) const
{
	if (Leader)
	{
		Leader->PrestreamTextures(Seconds, false);
	}
	for (USkeletalMeshComponent* Part : Parts)
	{
		if (Part)
		{
			Part->PrestreamTextures(Seconds, false);
		}
	}
}

void UCOMP_Avatar::ApplyShapes()
{
	for (const TPair<FName, float>& It : Shapes(Look))
	{
		Leader->SetMorphTarget(It.Key, It.Value);
		for (USkeletalMeshComponent* Part : Parts)
		{
			if (Part)
			{
				Part->SetMorphTarget(It.Key, It.Value);
			}
		}
	}
	for (float& It : Put)
	{
		It = MAX_flt;
	}
	PutFace();
	if (!Leader->PrimaryComponentTick.IsTickFunctionRegistered() || (GetWorld() && !GetWorld()->IsGameWorld()))
	{
		Leader->RefreshBoneTransforms(); // pictures from the editor: nobody ticks
	}
	for (USkeletalMeshComponent* Part : Parts)
	{
		if (Part && Part->LeaderPoseComponent.IsValid())
		{
			Part->UpdateFollowerComponent(); // the shapes at once, not with its next tick: a follower never refreshes by itself
		}
	}
}

void UCOMP_Avatar::Paint(UMeshComponent* On, ERYAvatarSlot Slot) const
{
	const bool bBody = Slot == ERYAvatarSlot::Num;
	const FRYAvatarPartRow* Row = bBody ? nullptr : FRYAvatarTables::Part(Slot, Look.Part(Slot));
	auto Chosen = [this](ERYAvatarColor Which, const FLinearColor& Else)
	{
		const FRYAvatarColorRow* Color = Which == ERYAvatarColor::Num ? nullptr : FRYAvatarTables::Color(FRYAvatar::PaletteOf(Which), Look.Color(Which));
		return Color ? Color->Color : Else;
	};
	auto Made = [Row](int32 i) { return Row && Row->Tints.IsValidIndex(i) ? Row->Tints[i] : FLinearColor::White; };

	const USkinnedMeshComponent* Skinned = Cast<USkinnedMeshComponent>(On);
	const USkeletalMesh* Mesh = Skinned ? Cast<USkeletalMesh>(Skinned->GetSkinnedAsset()) : nullptr;
	for (int32 i = 0; Mesh && i < Mesh->GetMaterials().Num(); ++i)
	{
		UMaterialInterface* Base = Mesh->GetMaterials()[i].MaterialInterface;
		if (!Base)
		{
			continue;
		}
		UMaterialInstanceDynamic* Paint = Cast<UMaterialInstanceDynamic>(On->GetMaterial(i));
		if (!Paint || Paint->Parent != Base)
		{
			Paint = UMaterialInstanceDynamic::Create(Base, On);
			On->SetMaterial(i, Paint);
		}
		Paint->SetVectorParameterValue(TEXT("SkinTone"), Chosen(ERYAvatarColor::Skin, OldTone));
		if (bBody)
		{
			// stubble has the beard's colour; TintC is the iris
			Paint->SetVectorParameterValue(TEXT("StubbleColor"), Chosen(ERYAvatarColor::Beard, Chosen(ERYAvatarColor::Hair, FLinearColor(0.05f, 0.03f, 0.02f))));
			Paint->SetVectorParameterValue(TEXT("TintC"), Chosen(ERYAvatarColor::Eyes, FLinearColor(0.22f, 0.12f, 0.05f)));
			Paint->SetScalarParameterValue(TEXT("Stubble"), Look.Mark(ERYAvatarMark::Stubble));
			Paint->SetScalarParameterValue(TEXT("Scar"), Look.Mark(ERYAvatarMark::Scar));
			Paint->SetScalarParameterValue(TEXT("Freckles"), Look.Mark(ERYAvatarMark::Freckles));
		}
		else
		{
			Paint->SetVectorParameterValue(TEXT("TintA"), Chosen(FRYAvatar::ColorOf(Slot), Made(0)));
			Paint->SetVectorParameterValue(TEXT("TintB"), Chosen(FRYAvatar::ColorOf(Slot, true), Row && Row->Tints.Num() < 2 ? Chosen(FRYAvatar::ColorOf(Slot), Made(0)) : Made(1))); // one colour: all of it
			Paint->SetVectorParameterValue(TEXT("TintC"), Made(2)); // not the player's to choose
		}
	}
}

void UCOMP_Avatar::DressHands()
{
	USkeletalMesh* Arms = OwnHands ? OwnArmsMesh() : nullptr;
	if (!Arms)
	{
		return;
	}
	OwnHands->SetHandMesh(Arms);
	Paint(OwnHands, ERYAvatarSlot::Num);
	const FRYAvatarPartRow* Top = RowOf(ERYAvatarSlot::Top);
	OwnHands->SetSleeve(Top ? Top->OwnSleeves.LoadSynchronous() : nullptr);
	if (UMeshComponent* Sleeve = OwnHands->GetSleeve())
	{
		Paint(Sleeve, ERYAvatarSlot::Top);
	}
	TMap<FName, float> Morphs;
	for (const TPair<FName, float>& It : Shapes(Look))
	{
		if (It.Value != 0.f)
		{
			Morphs.Add(It.Key, It.Value);
		}
	}
	OwnHands->SetShapes(Morphs);
}

bool UCOMP_Avatar::GetCard(FTransform& OutCard) const
{
	const FRYAvatarPartRow* Top = RowOf(ERYAvatarSlot::Top);
	if (!Top || !Top->bCard)
	{
		return false;
	}
	// Three points of the card go along with the shapes; together they are the card on this belly
	const FVector Up = Top->CardUp.GetSafeNormal(), Side = FVector::CrossProduct(Top->CardNormal, Top->CardUp).GetSafeNormal();
	FVector At[3] = { Top->CardAt, Top->CardAt + Up * 3.0, Top->CardAt + Side * 3.0 };
	const float Weight = Look.Shape(ERYAvatarShape::Weight);
	const float By[4] = { FMath::Max(0.f, Weight), FMath::Max(0.f, -Weight), Look.Shape(ERYAvatarShape::Bulk), Look.Shape(ERYAvatarShape::Belly) };
	for (int32 s = 0; s < 4; ++s)
	{
		for (int32 p = 0; p < 3; ++p)
		{
			if (Top->CardMoves.IsValidIndex(s * 3 + p))
			{
				At[p] += Top->CardMoves[s * 3 + p] * By[s];
			}
		}
	}
	FVector Normal = FVector::CrossProduct(At[1] - At[0], At[2] - At[0]).GetSafeNormal(); // up x (normal x up) = normal
	if (Normal.IsNearlyZero())
	{
		Normal = Top->CardNormal.GetSafeNormal();
	}
	OutCard = FTransform(FRotationMatrix::MakeFromXZ(Normal, At[1] - At[0]).ToQuat(), At[0]);
	return true;
}

void UCOMP_Avatar::GetHeadlamp(FVector& OutShift, float& OutScale) const
{
	const FRYAvatarPartRow* Under = RowOf(ERYAvatarSlot::Hat);
	Under = Under ? Under : RowOf(ERYAvatarSlot::Hair);
	const float Grows = HeadGrows * Look.Shape(ERYAvatarShape::HeadSize);
	OutScale = LampSize * (Under ? Under->HeadlampScale : LampSizeOnBald) * (1.f + Grows + HeadWidens * Look.Shape(ERYAvatarShape::HeadWide)) * (1.f + HeightStep * Look.Shape(ERYAvatarShape::Height));
	// the lamp's own middle is the head's, 20 cm above the point everything grows from
	OutShift = LampOnHead + (Under ? Under->HeadlampShift : LampOnBald) * HeadBy + (LampMiddle + LampOnHead - HeadMiddle) * FVector(0.0, 1.0, 1.0) * Grows;
}

FLinearColor UCOMP_Avatar::GetSkinTone() const
{
	const FRYAvatarColorRow* Skin = FRYAvatarTables::Color(ERYAvatarPalette::Skin, Look.Color(ERYAvatarColor::Skin));
	return Skin ? Skin->Color : OldTone;
}

bool UCOMP_Avatar::HasLongSleeves() const
{
	const FRYAvatarPartRow* Top = RowOf(ERYAvatarSlot::Top);
	return Top && Top->bLongSleeves;
}

FLinearColor UCOMP_Avatar::GetTopColor() const
{
	const USkeletalMeshComponent* Top = GetPart(ERYAvatarSlot::Top);
	FLinearColor Color(0.f, 0.f, 0.f, 0.f);
	if (const UMaterialInterface* Cloth = Top ? Top->GetMaterial(0) : nullptr)
	{
		Color.A = Cloth->GetVectorParameterValue(FMaterialParameterInfo(TEXT("TintA")), Color) ? 1.f : 0.f;
	}
	return Color;
}

float UCOMP_Avatar::GetBellyGrowth() const
{
	// w_fat and w_belly of Tools/Blender/avatar_kit_g161.py, at the navel
	return 1.f + 0.47f * FMath::Max(0.f, Look.Shape(ERYAvatarShape::Weight)) + 0.46f * Look.Shape(ERYAvatarShape::Belly) + 0.04f * Look.Shape(ERYAvatarShape::Bulk);
}

float UCOMP_Avatar::GetArmSpread() const
{
	const float Fat = FMath::Max(0.f, Look.Shape(ERYAvatarShape::Weight)), Bulk = Look.Shape(ERYAvatarShape::Bulk), Belly = Look.Shape(ERYAvatarShape::Belly);
	return FMath::Min(22.f, 14.f * Fat + 9.f * Bulk + 3.f * Belly);
}

FVector3f UCOMP_Avatar::GetBodyShape() const
{
	return FVector3f(FMath::Max(0.f, Look.Shape(ERYAvatarShape::Weight)), FMath::Max(0.f, Look.Shape(ERYAvatarShape::Belly)), FMath::Max(0.f, Look.Shape(ERYAvatarShape::Bulk)));
}

void UCOMP_Avatar::SyncWithLeader()
{
	if (!Leader)
	{
		return;
	}
	const bool bVisible = Leader->GetVisibleFlag();
	const TArray<float>& Data = Leader->GetCustomPrimitiveData().Data;
	for (USkeletalMeshComponent* Part : Parts)
	{
		if (!Part)
		{
			continue;
		}
		if (Part->GetVisibleFlag() != bVisible)
		{
			Part->SetVisibility(bVisible);
		}
		if (Part->bHiddenInGame != Leader->bHiddenInGame)
		{
			Part->SetHiddenInGame(Leader->bHiddenInGame);
		}
		if (Part->bOwnerNoSee != Leader->bOwnerNoSee)
		{
			Part->SetOwnerNoSee(Leader->bOwnerNoSee);
		}
		if (Part->bOnlyOwnerSee != Leader->bOnlyOwnerSee)
		{
			Part->SetOnlyOwnerSee(Leader->bOnlyOwnerSee);
		}
		if (Part->bCastHiddenShadow != Leader->bCastHiddenShadow)
		{
			Part->SetCastHiddenShadow(Leader->bCastHiddenShadow);
		}
		const FLightingChannels& Now = Part->LightingChannels, & Want = Leader->LightingChannels;
		if (Now.bChannel0 != Want.bChannel0 || Now.bChannel1 != Want.bChannel1 || Now.bChannel2 != Want.bChannel2)
		{
			Part->SetLightingChannels(Want.bChannel0, Want.bChannel1, Want.bChannel2);
		}
		if (Data.Num() > 0 && Part->GetCustomPrimitiveData().Data != Data)
		{
			for (int32 i = 0; i < Data.Num(); ++i)
			{
				Part->SetCustomPrimitiveDataFloat(i, Data[i]);
			}
		}
	}
}

void UCOMP_Avatar::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	SinceSync += DeltaTime;
	if (SinceSync >= RestTick * 0.9f) // a moving face ticks every frame, the rest need not
	{
		SinceSync = 0.f;
		SyncWithLeader();
	}
	MoveFace(DeltaTime);
}

void UCOMP_Avatar::Show(ERYAvatarMood Mood, float Seconds, float By, float Delay)
{
	ShownMood = Mood;
	ShownBy = By;
	ShownFor = Seconds;
	ShownIn = Delay;
}

void UCOMP_Avatar::LaughAt(const AActor* Fallen)
{
	const UWorld* World = Fallen ? Fallen->GetWorld() : nullptr;
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	for (TObjectIterator<UCOMP_Avatar> It; It; ++It) // falls are rare and avatars few
	{
		const AActor* Who = It->GetOwner();
		if (!Who || Who == Fallen || It->GetWorld() != World || !It->Leader || It->BodyMood != ERYAvatarMood::Calm || It->ShownFor > 0.f)
		{
			continue;
		}
		const FVector To = Fallen->GetActorLocation() - It->Leader->Bounds.Origin;
		// the models face their own +Y
		if (To.SizeSquared() < FMath::Square(900.0) && (To.GetSafeNormal() | It->Leader->GetRightVector()) > 0.2)
		{
			It->Show(ERYAvatarMood::Laugh, FMath::FRandRange(1.8f, 3.2f), 1.f, FMath::FRandRange(0.3f, 0.8f));
		}
	}
}

void UCOMP_Avatar::GoalOf(ERYAvatarMood Mood, float By, float Now, float (&Goal)[NumFace]) const
{
	const FMoodFace& To = MoodFaces[static_cast<int32>(Mood)];
	for (int32 i = 0; i < MouthSide; ++i)
	{
		Goal[i] = To.Add[i] * By;
	}
	if (Mood == ERYAvatarMood::Laugh)
	{
		Goal[MouthOpen] *= 0.80f + 0.20f * FMath::Sin(Now * 15.f);
	}
	else if (Mood == ERYAvatarMood::Sleep)
	{
		Goal[MouthOpen] *= 1.f + 0.9f * FMath::Sin(Now * 1.6f);
	}
	if (Voice > 0.f)
	{
		// vowels: wide and round by turns, the jaw follows how loud he is
		Goal[MouthOpen] = FMath::Max(Goal[MouthOpen] * (1.f - 0.5f * Voice), 0.72f * Voice * (0.72f + 0.28f * FMath::Sin(Now * 19.f)));
		Goal[MouthWide] += Voice * (-0.35f + 0.65f * FMath::Sin(Now * 7.3f) * FMath::Sin(Now * 3.1f));
		Goal[BrowUp] += Voice * (0.25f + 0.35f * FMath::Sin(Now * 2.3f));
	}
	Goal[LookX] = Mood == ERYAvatarMood::Dizzy ? 0.8f * FMath::Cos(Now * 5.f) : Gaze.X;
	Goal[LookY] = Mood == ERYAvatarMood::Dizzy ? 0.6f * FMath::Sin(Now * 5.f) : Gaze.Y;
}

void UCOMP_Avatar::Glance(const FVector& From, float DeltaTime)
{
	NextGlance -= DeltaTime;
	const int32 Bone = Leader->GetBoneIndex(TEXT("Head"));
	const USkeletalMesh* Body = Leader->GetSkeletalMeshAsset();
	if (Bone != INDEX_NONE && Body)
	{
		// the head as it is now against the rest pose: where do his eyes look when they look straight ahead?
		const FTransform Rest = FAnimationRuntime::GetComponentSpaceTransform(Body->GetRefSkeleton(), Body->GetRefSkeleton().GetRefBonePose(), Bone);
		const FTransform Now = Rest.Inverse() * Leader->GetBoneTransform(Bone);
		const FVector To = Now.InverseTransformPosition(From) - BetweenEyes; // the rest pose's own space: X his left, Y ahead
		if (To.SizeSquared() < FMath::Square(45.0))
		{
			Gaze = FVector2f::ZeroVector; // his own eyes: in a mirror he looks where the player looks
			return;
		}
		const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(To.X, To.Y)), Pitch = FMath::RadiansToDegrees(FMath::Atan2(To.Z, FVector2D(To.X, To.Y).Size()));
		if (To.SizeSquared() < FMath::Square(GazeRange) && FMath::Abs(Yaw) < 42.f && FMath::Abs(Pitch) < 38.f)
		{
			Gaze = FVector2f(FMath::Clamp(Yaw / LookTurn, -1.25f, 1.25f), FMath::Clamp(Pitch / LookTurn, -0.9f, 0.9f));
			NextGlance = FMath::Max(NextGlance, 0.4f);
			return;
		}
	}
	if (NextGlance <= 0.f)
	{
		const bool bAhead = FMath::FRand() < 0.45f;
		Gaze = bAhead ? FVector2f::ZeroVector : FVector2f(FMath::FRandRange(-0.9f, 0.9f), FMath::FRandRange(-0.35f, 0.3f));
		NextGlance = FMath::FRandRange(0.7f, 3.4f);
	}
}

void UCOMP_Avatar::MoveFace(float DeltaTime)
{
	if (ShownIn > 0.f)
	{
		ShownIn -= DeltaTime;
	}
	else
	{
		ShownFor = FMath::Max(0.f, ShownFor - DeltaTime);
	}
	const APlayerCameraManager* Eyes = bFaceMoves && Leader && Look.bSet && Leader->WasRecentlyRendered(0.3f) ? UGameplayStatics::GetPlayerCameraManager(this, 0) : nullptr;
	const FVector From = Viewer.IsValid() ? Viewer->GetComponentLocation() : Eyes ? Eyes->GetCameraLocation() : FVector::ZeroVector;
	if (!Eyes || FVector::DistSquared(From, Leader->Bounds.Origin) > FMath::Square(FaceRange))
	{
		if (GetComponentTickInterval() != RestTick)
		{
			SetComponentTickInterval(RestTick);
		}
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds() + GetUniqueID() % 97;
	const bool bShown = ShownFor > 0.f && ShownIn <= 0.f;
	const ERYAvatarMood Mood = bShown ? ShownMood : BodyMood;
	const float By = FMath::Clamp(bShown ? ShownBy : BodyMoodBy, 0.f, 1.f);

	// the voice as it is heard; quickly open, slowly shut
	const float Loud = Talker.IsValid() ? FMath::Clamp(FMath::Sqrt(FMath::Max(0.f, Talker->GetVoiceLevel())) * 1.7f, 0.f, 1.f) : 0.f;
	Voice = FMath::FInterpTo(Voice, Loud > 0.12f ? Loud : 0.f, DeltaTime, Loud > Voice ? 26.f : 11.f);
	Voice = Voice < 0.01f ? 0.f : Voice;

	Glance(From, DeltaTime);
	float Goal[NumFace];
	Goal[MouthSide] = Goal[BrowOne] = 0.f;
	GoalOf(Mood, By, Now, Goal);
	bool bMoving = Voice > 0.f || Mood == ERYAvatarMood::Laugh || Mood == ERYAvatarMood::Dizzy;
	for (int32 i = 0; i < NumFace; ++i)
	{
		Face[i] = FMath::FInterpTo(Face[i], Goal[i], DeltaTime, i >= LookX ? 24.f : i == MouthOpen ? 20.f : 9.f);
		bMoving |= FMath::Abs(Face[i] - Goal[i]) > 0.02f;
	}
	const float Own = FMath::Lerp(1.f, MoodFaces[static_cast<int32>(Mood)].Own, By);
	OwnGrin = FMath::FInterpTo(OwnGrin, Own, DeltaTime, 9.f);
	bMoving |= FMath::Abs(OwnGrin - Own) > 0.02f;

	if (Mood == ERYAvatarMood::Sleep)
	{
		Shut = FMath::FInterpTo(Shut, 1.f, DeltaTime, 6.f);
		BlinkAge = -1.f;
		bMoving |= Shut < 0.98f;
	}
	else if (BlinkAge < 0.f)
	{
		Shut = FMath::FInterpTo(Shut, 0.f, DeltaTime, 8.f); // he wakes up
		Shut = Shut < 0.01f ? 0.f : Shut;
		bMoving |= Shut > 0.f;
		NextBlink -= DeltaTime;
		if (NextBlink <= 0.f)
		{
			BlinkAge = 0.f;
			bMoving = true;
		}
	}
	else
	{
		BlinkAge += DeltaTime;
		bMoving = true;
		Shut = FMath::Sin(PI * FMath::Min(1.f, BlinkAge / BlinkSeconds));
		if (BlinkAge >= BlinkSeconds)
		{
			Shut = 0.f;
			BlinkAge = -1.f;
			NextBlink = FMath::FRand() < 0.15f ? 0.15f : FMath::FRandRange(2.2f, 5.5f);
		}
	}
	PutFace();
	const float Tick = bMoving ? 0.f : RestTick;
	if (GetComponentTickInterval() != Tick)
	{
		SetComponentTickInterval(Tick); // every frame while something moves
	}
}

void UCOMP_Avatar::Freeze(ERYAvatarMood Mood, float By, float InVoice)
{
	bFaceMoves = false;
	Voice = InVoice;
	Gaze = FVector2f::ZeroVector;
	GoalOf(Mood, By, 0.35f, Face);
	OwnGrin = FMath::Lerp(1.f, MoodFaces[static_cast<int32>(Mood)].Own, By);
	Shut = Mood == ERYAvatarMood::Sleep ? 1.f : 0.f;
	if (Leader && Look.bSet)
	{
		ApplyShapes();
	}
}

void UCOMP_Avatar::PutFace()
{
	static const FName Blink(TEXT("Blink"));
	static const TArray<FName> Names = []
	{
		TArray<FName> Out;
		for (const TCHAR* It : FaceNames)
		{
			Out.Emplace(It);
		}
		return Out;
	}();
	uint32 Touched = 0;
	auto Set = [this, &Touched](int32 i, const FName Name, float Value)
	{
		if (FMath::Abs(Value - Put[i]) < 0.004f)
		{
			return;
		}
		Put[i] = Value;
		Leader->SetMorphTarget(Name, Value);
		for (int32 p = 0; p < FRYAvatar::NumSlots; ++p)
		{
			const USkeletalMesh* Mesh = Parts[p] ? Parts[p]->GetSkeletalMeshAsset() : nullptr;
			if (Mesh && Mesh->FindMorphTarget(Name))
			{
				Parts[p]->SetMorphTarget(Name, Value);
				Touched |= 1u << p;
			}
		}
	};
	for (int32 i = 0; i < NumFace; ++i)
	{
		const float Own = FaceSliders[i] == ERYAvatarShape::Num ? 0.f : Look.Shape(FaceSliders[i]);
		float Value = i == MouthSide || i == BrowOne ? Own * OwnGrin : Own + Face[i];
		Value = i == MouthOpen ? FMath::Clamp(Value, 0.f, 1.f) : FMath::Clamp(Value, -1.5f, 1.5f);
		if (i == LidTop || i == LidLow || i == LidTilt)
		{
			Value *= 1.f - Shut; // shut is shut, whatever lids he has
		}
		Set(i, Names[i], Value);
	}
	Set(NumFace, Blink, Shut);
	for (int32 p = 0; p < FRYAvatar::NumSlots; ++p)
	{
		if ((Touched & (1u << p)) && Parts[p]->LeaderPoseComponent.IsValid())
		{
			Parts[p]->UpdateFollowerComponent();
		}
	}
}

void UCOMP_Avatar::OnComponentDestroyed(bool bDestroyingHierarchy)
{
	if (Loading.IsValid())
	{
		Loading->CancelHandle();
		Loading.Reset();
	}
	for (TObjectPtr<USkeletalMeshComponent>& Part : Parts)
	{
		if (Part && !Part->IsBeingDestroyed())
		{
			Part->DestroyComponent();
		}
		Part = nullptr;
	}
	Super::OnComponentDestroyed(bDestroyingHierarchy);
}
