#include "Core/RYKeys.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Misc/ConfigCacheIni.h"

namespace
{
	const TCHAR* const KeySection = TEXT("RocketYard.Keys");

	struct FKeyBook
	{
		TArray<FKey> Mine;
		TMap<FKey, FKey> ToMeaning; // only what differs; a key that lost its job leads to an invalid one
		int32 Revision = 0;
		bool bLoaded = false;

		void Use(const TArray<FKey>& Keys)
		{
			const TArray<RYKeys::FAction>& All = RYKeys::Actions();
			Mine = Keys;
			ToMeaning.Reset();
			for (int32 i = 0; i < All.Num(); ++i)
			{
				if (Mine[i] != All[i].Key)
				{
					ToMeaning.Add(Mine[i], All[i].Key);
				}
			}
			for (const RYKeys::FAction& Action : All)
			{
				if (!Mine.Contains(Action.Key))
				{
					ToMeaning.Add(Action.Key, FKey());
				}
			}
		}
	};

	/** What a player may put on an action: a key or a side button of the mouse, not what the game or the engine needs for itself */
	bool CanBeGiven(const FKey& Key)
	{
		static const TSet<FKey> Taken = { EKeys::Escape, EKeys::Enter, EKeys::LeftMouseButton, EKeys::RightMouseButton, EKeys::MouseScrollUp, EKeys::MouseScrollDown,
			EKeys::F1, EKeys::F2, EKeys::F3, EKeys::F4, EKeys::F5, EKeys::F6, EKeys::F7, EKeys::F8, EKeys::F9, EKeys::F10, EKeys::F11, EKeys::F12,
			EKeys::Tilde, EKeys::LeftCommand, EKeys::RightCommand, EKeys::AnyKey };
		return Key.IsValid() && Key.IsDigital() && !Key.IsGamepadKey() && !Key.IsTouch() && !Key.IsGesture() && !Key.IsAxis1D() && !Key.IsAxis2D() && !Taken.Contains(Key);
	}

	FKeyBook& Book()
	{
		static FKeyBook B;
		if (!B.bLoaded && GConfig)
		{
			B.bLoaded = true;
			TArray<FKey> Keys = RYKeys::Defaults();
			const TArray<RYKeys::FAction>& All = RYKeys::Actions();
			for (int32 i = 0; i < All.Num(); ++i)
			{
				FString Name;
				if (GConfig->GetString(KeySection, All[i].Id, Name, GGameUserSettingsIni) && CanBeGiven(FKey(*Name)))
				{
					Keys[i] = FKey(*Name);
				}
			}
			// a file somebody has written in: two actions on one key would leave one of them without
			const bool bGood = TSet<FKey>(Keys).Num() == Keys.Num();
			B.Use(bGood ? Keys : RYKeys::Defaults());
		}
		return B;
	}

	FString Big(FString Line)
	{
		static const FString Small = TEXT("iıöüşçğ");
		static const FString Capital = TEXT("İIÖÜŞÇĞ");
		for (TCHAR& C : Line)
		{
			int32 At = INDEX_NONE;
			C = Small.FindChar(C, At) ? Capital[At] : FChar::ToUpper(C);
		}
		return Line;
	}

	/** The action whose key is written like that; INDEX_NONE: no key of his */
	int32 ActionWritten(const FString& Word)
	{
		return RYKeys::Actions().IndexOfByPredicate([&Word](const RYKeys::FAction& Action)
		{
			return Word == Action.Written || Word == Action.Key.GetFName().ToString() || (Action.Key == EKeys::SpaceBar && Word == TEXT("SPACE"));
		});
	}
}

const TArray<RYKeys::FAction>& RYKeys::Actions()
{
	static const TArray<FAction> All = {
		{ TEXT("Forward"), EKeys::W, TEXT("W"), TEXT("İleri"), EGroup::Move },
		{ TEXT("Back"), EKeys::S, TEXT("S"), TEXT("Geri"), EGroup::Move },
		{ TEXT("Left"), EKeys::A, TEXT("A"), TEXT("Sola"), EGroup::Move },
		{ TEXT("Right"), EKeys::D, TEXT("D"), TEXT("Sağa"), EGroup::Move },
		{ TEXT("Jump"), EKeys::SpaceBar, TEXT("BOŞLUK"), TEXT("Zıpla"), EGroup::Move },
		{ TEXT("Sprint"), EKeys::LeftShift, TEXT("SHIFT"), TEXT("Koş"), EGroup::Move },
		{ TEXT("Crouch"), EKeys::LeftControl, TEXT("CTRL"), TEXT("Eğil, sessiz yürü"), EGroup::Move },
		{ TEXT("Camera"), EKeys::C, TEXT("C"), TEXT("Kamerayı değiştir"), EGroup::Move },

		{ TEXT("Use"), EKeys::E, TEXT("E"), TEXT("Al, bırak, kullan"), EGroup::Use },
		{ TEXT("Ride"), EKeys::F, TEXT("F"), TEXT("Otur, bin, kalk, it"), EGroup::Use },
		{ TEXT("Drop"), EKeys::Q, TEXT("Q"), TEXT("Elindekini yere bırak"), EGroup::Use },
		{ TEXT("Untie"), EKeys::G, TEXT("G"), TEXT("Roket sandalyesini çöz"), EGroup::Use },
		{ TEXT("Ash"), EKeys::R, TEXT("R"), TEXT("Küllük, bahsi tekrarla"), EGroup::Use },
		{ TEXT("Tea"), EKeys::X, TEXT("X"), TEXT("Çay iç, bahsi katla"), EGroup::Use },
		{ TEXT("Rules"), EKeys::H, TEXT("H"), TEXT("Masada kuralları aç"), EGroup::Use },

		{ TEXT("Pickaxe"), EKeys::One, TEXT("1"), TEXT("Kazma"), EGroup::Tools },
		{ TEXT("Axe"), EKeys::Two, TEXT("2"), TEXT("Balta"), EGroup::Tools },
		{ TEXT("Rod"), EKeys::Three, TEXT("3"), TEXT("Olta"), EGroup::Tools },
		{ TEXT("Lamp"), EKeys::T, TEXT("T"), TEXT("Kafa lambası"), EGroup::Tools },
		{ TEXT("Vacuum"), EKeys::Five, TEXT("5"), TEXT("Toprak süpürgesi"), EGroup::Tools },
		{ TEXT("Saw"), EKeys::Six, TEXT("6"), TEXT("Testere"), EGroup::Tools },
		{ TEXT("Smoke"), EKeys::Seven, TEXT("7"), TEXT("Sigara"), EGroup::Tools },
		{ TEXT("Net"), EKeys::Eight, TEXT("8"), TEXT("Balık ağı"), EGroup::Tools },
		{ TEXT("Hands"), EKeys::Zero, TEXT("0"), TEXT("Aleti kaldır"), EGroup::Tools },

		{ TEXT("Bag"), EKeys::Tab, TEXT("TAB"), TEXT("Çanta"), EGroup::Other },
		{ TEXT("Talk"), EKeys::V, TEXT("V"), TEXT("Bas konuş"), EGroup::Other },
		{ TEXT("Guide"), EKeys::CapsLock, TEXT("CAPS"), TEXT("Öğreticiyi kapat, aç"), EGroup::Other },
		{ TEXT("Pause"), EKeys::P, TEXT("P"), TEXT("Duraklat"), EGroup::Other },
	};
	return All;
}

TArray<FKey> RYKeys::Defaults()
{
	TArray<FKey> Keys;
	for (const FAction& Action : Actions())
	{
		Keys.Add(Action.Key);
	}
	return Keys;
}

TArray<FKey> RYKeys::Current()
{
	const FKeyBook& B = Book();
	return B.bLoaded ? B.Mine : Defaults();
}

void RYKeys::Save(const TArray<FKey>& Keys)
{
	const TArray<FAction>& All = Actions();
	FKeyBook& B = Book();
	if (Keys.Num() != All.Num() || Keys == B.Mine)
	{
		return;
	}
	// what is held down now would never be let go of under its new meaning
	if (GEngine)
	{
		for (const FWorldContext& Context : GEngine->GetWorldContexts())
		{
			if (!Context.World())
			{
				continue;
			}
			for (FConstPlayerControllerIterator It = Context.World()->GetPlayerControllerIterator(); It; ++It)
			{
				if (APlayerController* PC = It->Get(); PC && PC->IsLocalController())
				{
					PC->FlushPressedKeys();
				}
			}
		}
	}
	B.Use(Keys);
	++B.Revision;
	if (GConfig)
	{
		for (int32 i = 0; i < All.Num(); ++i)
		{
			if (Keys[i] == All[i].Key)
			{
				GConfig->RemoveKey(KeySection, All[i].Id, GGameUserSettingsIni);
			}
			else
			{
				GConfig->SetString(KeySection, All[i].Id, *Keys[i].GetFName().ToString(), GGameUserSettingsIni);
			}
		}
		GConfig->Flush(false, GGameUserSettingsIni);
	}
	OnChanged().Broadcast();
}

bool RYKeys::Give(TArray<FKey>& Keys, int32 Action, const FKey& Key)
{
	if (!Keys.IsValidIndex(Action) || !CanBeGiven(Key))
	{
		return false;
	}
	if (const int32 Other = Keys.Find(Key); Other != INDEX_NONE)
	{
		Keys[Other] = Keys[Action];
	}
	Keys[Action] = Key;
	return true;
}

FKey RYKeys::Meant(const FKey& Pressed)
{
	const FKey* Meaning = Book().ToMeaning.Find(Pressed);
	return Meaning ? *Meaning : Pressed;
}

FKey RYKeys::KeyFor(const FKey& Meaning)
{
	const FKeyBook& B = Book();
	const int32 At = Actions().IndexOfByPredicate([&Meaning](const FAction& Action) { return Action.Key == Meaning; });
	return B.Mine.IsValidIndex(At) ? B.Mine[At] : Meaning;
}

FString RYKeys::Label(const FKey& Key)
{
	static const TMap<FKey, FString> Named = {
		{ EKeys::RightShift, TEXT("SAĞ SHIFT") }, { EKeys::RightControl, TEXT("SAĞ CTRL") }, { EKeys::LeftAlt, TEXT("ALT") }, { EKeys::RightAlt, TEXT("ALT GR") },
		{ EKeys::CapsLock, TEXT("CAPS") }, { EKeys::BackSpace, TEXT("SİL") }, { EKeys::Delete, TEXT("DELETE") }, { EKeys::Insert, TEXT("INSERT") },
		{ EKeys::PageUp, TEXT("PG UP") }, { EKeys::PageDown, TEXT("PG DN") }, { EKeys::Up, TEXT("YUKARI") }, { EKeys::Down, TEXT("AŞAĞI") },
		{ EKeys::Left, TEXT("SOL OK") }, { EKeys::Right, TEXT("SAĞ OK") }, { EKeys::Four, TEXT("4") }, { EKeys::Nine, TEXT("9") },
		{ EKeys::MiddleMouseButton, TEXT("ORTA TIK") }, { EKeys::ThumbMouseButton, TEXT("FARE 4") }, { EKeys::ThumbMouseButton2, TEXT("FARE 5") },
		{ EKeys::NumPadZero, TEXT("NUM 0") }, { EKeys::NumPadOne, TEXT("NUM 1") }, { EKeys::NumPadTwo, TEXT("NUM 2") }, { EKeys::NumPadThree, TEXT("NUM 3") },
		{ EKeys::NumPadFour, TEXT("NUM 4") }, { EKeys::NumPadFive, TEXT("NUM 5") }, { EKeys::NumPadSix, TEXT("NUM 6") }, { EKeys::NumPadSeven, TEXT("NUM 7") },
		{ EKeys::NumPadEight, TEXT("NUM 8") }, { EKeys::NumPadNine, TEXT("NUM 9") }, { EKeys::Add, TEXT("NUM +") }, { EKeys::Subtract, TEXT("NUM -") },
		{ EKeys::Multiply, TEXT("NUM *") }, { EKeys::Divide, TEXT("NUM /") }, { EKeys::Decimal, TEXT("NUM .") } };
	if (const FString* Name = Named.Find(Key))
	{
		return *Name;
	}
	if (const FAction* Action = Actions().FindByPredicate([&Key](const FAction& A) { return A.Key == Key; }))
	{
		return Action->Written;
	}
	return Key.IsValid() ? Big(Key.GetDisplayName(false).ToString()) : FString(TEXT("-"));
}

FString RYKeys::Shown(const FString& Written)
{
	const FKeyBook& B = Book();
	if (B.ToMeaning.Num() == 0)
	{
		return Written;
	}
	FString Out, Word;
	auto Put = [&Out, &Word, &B]()
	{
		const int32 At = Word.IsEmpty() ? INDEX_NONE : ActionWritten(Big(Word));
		Out += At != INDEX_NONE && B.Mine[At] != Actions()[At].Key ? Label(B.Mine[At]) : Word;
		Word.Reset();
	};
	for (const TCHAR C : Written)
	{
		if (C == TEXT(' ') || C == TEXT('/') || C == TEXT(',') || C == TEXT('+') || C == TEXT('-'))
		{
			Put();
			Out.AppendChar(C);
		}
		else
		{
			Word.AppendChar(C);
		}
	}
	Put();
	return Out;
}

FString RYKeys::InText(const FString& Sentence)
{
	if (Book().ToMeaning.Num() == 0 || !Sentence.Contains(TEXT("[")))
	{
		return Sentence;
	}
	FString Out;
	for (int32 From = 0; From < Sentence.Len();)
	{
		const int32 Open = Sentence.Find(TEXT("["), ESearchCase::CaseSensitive, ESearchDir::FromStart, From);
		const int32 Close = Open == INDEX_NONE ? INDEX_NONE : Sentence.Find(TEXT("]"), ESearchCase::CaseSensitive, ESearchDir::FromStart, Open);
		if (Close == INDEX_NONE)
		{
			Out += Sentence.Mid(From);
			break;
		}
		Out += Sentence.Mid(From, Open + 1 - From);
		const FString Inside = Sentence.Mid(Open + 1, Close - Open - 1);
		Out += ActionWritten(Big(Inside)) != INDEX_NONE ? Shown(Inside) : Inside;
		From = Close;
	}
	return Out;
}

int32 RYKeys::Revision()
{
	return Book().Revision;
}

RYKeys::FOnChanged& RYKeys::OnChanged()
{
	static FOnChanged Changed;
	return Changed;
}
